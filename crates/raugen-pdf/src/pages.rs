use std::collections::HashSet;

use lopdf::{Document, Object, ObjectId};

use crate::error::{Error, Result};

const INHERITED_KEYS: [&[u8]; 4] = [b"MediaBox", b"CropBox", b"Resources", b"Rotate"];

/// Walk `/Parent` until `key` is found, skipping null and missing references.
pub fn inherited_page_attribute(
    doc: &Document,
    page_id: ObjectId,
    key: &[u8],
) -> Result<Option<Object>> {
    let mut current = page_id;
    let mut visited = HashSet::new();
    loop {
        if !visited.insert(current) {
            return Err(lopdf::Error::ReferenceCycle(current).into());
        }
        let node = doc.get_dictionary(current)?;
        if let Ok(value) = node.get(key) {
            match doc.dereference(value) {
                Ok((_, Object::Null)) | Err(lopdf::Error::ObjectNotFound(_)) => {}
                Ok(_) => return Ok(Some(value.clone())),
                Err(error) => return Err(error.into()),
            }
        }
        match node.get(b"Parent") {
            Err(_) | Ok(Object::Null) => return Ok(None),
            Ok(parent) => current = parent.as_reference()?,
        }
    }
}

/// Copy inherited `/MediaBox`, `/CropBox`, `/Resources`, and `/Rotate` onto the page.
pub fn materialize_page_attributes(doc: &Document, page_id: ObjectId) -> Result<lopdf::Dictionary> {
    let mut page = doc.get_dictionary(page_id)?.clone();
    let media_box = inherited_page_attribute(doc, page_id, b"MediaBox")?
        .ok_or_else(|| lopdf::Error::DictKey("MediaBox".to_string()))?;
    let crop_box =
        inherited_page_attribute(doc, page_id, b"CropBox")?.unwrap_or_else(|| media_box.clone());
    let resources = inherited_page_attribute(doc, page_id, b"Resources")?
        .unwrap_or_else(|| Object::Dictionary(lopdf::Dictionary::new()));
    let rotation = inherited_page_attribute(doc, page_id, b"Rotate")?.unwrap_or(Object::Integer(0));
    page.set("MediaBox", media_box);
    page.set("CropBox", crop_box);
    page.set("Resources", resources);
    page.set("Rotate", rotation);
    Ok(page)
}

/// Materialize inherited attributes on every page so later tree rebuilds stay valid.
pub fn materialize_all_pages(doc: &mut Document) -> Result<()> {
    let pages: Vec<ObjectId> = doc.get_pages().into_values().collect();
    for page_id in pages {
        let page = materialize_page_attributes(doc, page_id)?;
        doc.objects.insert(page_id, Object::Dictionary(page));
    }
    Ok(())
}

/// Replace the page tree with a flat list of page object ids.
pub fn rebuild_page_tree(doc: &mut Document, page_ids: &[ObjectId]) -> Result<()> {
    let pages_id = doc.catalog()?.get(b"Pages")?.as_reference()?;

    for &page_id in page_ids {
        let page = doc.get_dictionary_mut(page_id)?;
        page.set("Type", "Page");
        page.set("Parent", pages_id);
    }

    let pages = doc.get_dictionary_mut(pages_id)?;
    pages.set("Type", "Pages");
    pages.set(
        "Kids",
        page_ids
            .iter()
            .copied()
            .map(Object::Reference)
            .collect::<Vec<_>>(),
    );
    pages.set("Count", page_ids.len() as i64);
    pages.remove(b"Parent");
    for key in INHERITED_KEYS {
        pages.remove(key);
    }

    // Outlines and form fields can still name pages that left the tree.
    if let Ok(catalog) = doc.catalog_mut() {
        catalog.remove(b"Outlines");
    }

    doc.prune_objects();
    doc.renumber_objects();
    Ok(())
}

pub fn page_count(doc: &Document) -> u32 {
    doc.get_pages().len() as u32
}

pub fn require_pages(doc: &Document, pages: &[u32]) -> Result<()> {
    if pages.is_empty() {
        return Err(Error::EmptySelection);
    }
    let page_count = page_count(doc);
    for &page in pages {
        if page == 0 || page > page_count {
            return Err(Error::PageOutOfRange { page, page_count });
        }
    }
    Ok(())
}

pub fn page_id(doc: &Document, page: u32) -> Result<ObjectId> {
    let pages = doc.get_pages();
    let page_count = pages.len() as u32;
    pages
        .get(&page)
        .copied()
        .ok_or(Error::PageOutOfRange { page, page_count })
}

pub fn number_value(doc: &Document, object: &Object) -> Result<f64> {
    let (_, object) = doc.dereference(object)?;
    object.as_float_f64().map_err(Error::from)
}

pub fn media_box_size(doc: &Document, page_id: ObjectId) -> Result<(f64, f64)> {
    let media_box = inherited_page_attribute(doc, page_id, b"MediaBox")?
        .ok_or_else(|| lopdf::Error::DictKey("MediaBox".to_string()))?;
    let (_, media_box) = doc.dereference(&media_box)?;
    let values = media_box.as_array()?;
    if values.len() != 4 {
        return Err(lopdf::Error::ObjectType {
            expected: "MediaBox array of 4 numbers",
            found: media_box.enum_variant(),
        }
        .into());
    }
    let llx = number_value(doc, &values[0])?;
    let lly = number_value(doc, &values[1])?;
    let urx = number_value(doc, &values[2])?;
    let ury = number_value(doc, &values[3])?;
    Ok((urx - llx, ury - lly))
}

pub fn effective_rotation(doc: &Document, page_id: ObjectId) -> Result<i32> {
    match inherited_page_attribute(doc, page_id, b"Rotate")? {
        None => Ok(0),
        Some(value) => {
            let (_, value) = doc.dereference(&value)?;
            let degrees = match value {
                Object::Integer(degrees) => *degrees as i32,
                Object::Real(degrees) => *degrees as i32,
                other => {
                    return Err(lopdf::Error::ObjectType {
                        expected: "Integer",
                        found: other.enum_variant(),
                    }
                    .into());
                }
            };
            Ok(normalize_rotation(degrees))
        }
    }
}

pub fn normalize_rotation(degrees: i32) -> i32 {
    degrees.rem_euclid(360)
}

/// Parse `1,3-5,2` into 1-based page numbers. Descending ranges are allowed.
pub fn parse_page_spec(spec: &str) -> Result<Vec<u32>> {
    let spec = spec.trim();
    if spec.is_empty() {
        return Err(Error::InvalidPageSpec("empty page list".into()));
    }

    let mut pages = Vec::new();
    for raw_part in spec.split(',') {
        let part = raw_part.trim();
        if part.is_empty() {
            return Err(Error::InvalidPageSpec(format!("empty entry in '{spec}'")));
        }
        if let Some((start, end)) = part.split_once('-') {
            let start = parse_page_number(start.trim(), spec)?;
            let end = parse_page_number(end.trim(), spec)?;
            if start <= end {
                pages.extend(start..=end);
            } else {
                pages.extend((end..=start).rev());
            }
        } else {
            pages.push(parse_page_number(part, spec)?);
        }
    }

    if pages.is_empty() {
        return Err(Error::EmptySelection);
    }
    Ok(pages)
}

fn parse_page_number(value: &str, spec: &str) -> Result<u32> {
    let page: u32 = value.parse().map_err(|_| {
        Error::InvalidPageSpec(format!("'{value}' is not a page number in '{spec}'"))
    })?;
    if page == 0 {
        return Err(Error::InvalidPageSpec("page numbers start at 1".into()));
    }
    Ok(page)
}
