use std::collections::HashSet;
use std::path::Path;

use lopdf::{Document, decode_text_string};

use crate::error::{Error, Result};
use crate::pages::{
    effective_rotation, materialize_all_pages, media_box_size, normalize_rotation, page_count,
    page_id, rebuild_page_tree, require_pages,
};

/// Document-level metadata and per-page geometry.
#[derive(Debug, Clone, PartialEq)]
pub struct DocumentInfo {
    pub version: String,
    pub page_count: u32,
    pub title: Option<String>,
    pub author: Option<String>,
    pub subject: Option<String>,
    pub keywords: Option<String>,
    pub creator: Option<String>,
    pub producer: Option<String>,
    pub pages: Vec<PageInfo>,
}

/// Size and rotation of one page. Page numbers are 1-based.
#[derive(Debug, Clone, PartialEq)]
pub struct PageInfo {
    pub number: u32,
    pub width: f64,
    pub height: f64,
    pub rotation: i32,
}

/// An in-memory PDF document.
#[derive(Debug, Clone)]
pub struct Pdf {
    doc: Document,
}

impl Pdf {
    /// Load a PDF from a path. Encrypted files are refused.
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        Self::from_document(Document::load(path)?)
    }

    /// Load a PDF from bytes. Encrypted files are refused.
    pub fn from_bytes(bytes: &[u8]) -> Result<Self> {
        Self::from_document(Document::load_mem(bytes)?)
    }

    fn from_document(doc: Document) -> Result<Self> {
        if doc.is_encrypted() || doc.was_encrypted() {
            return Err(Error::Encrypted);
        }
        Ok(Self { doc })
    }

    /// Write the document to a path.
    pub fn save(&self, path: impl AsRef<Path>) -> Result<()> {
        let mut doc = self.doc.clone();
        doc.save(path)?;
        Ok(())
    }

    /// Serialize the document to bytes.
    pub fn to_bytes(&self) -> Result<Vec<u8>> {
        let mut doc = self.doc.clone();
        let mut bytes = Vec::new();
        doc.save_to(&mut bytes)?;
        Ok(bytes)
    }

    /// Number of pages.
    pub fn page_count(&self) -> u32 {
        page_count(&self.doc)
    }

    /// PDF version string from the file header.
    pub fn version(&self) -> &str {
        &self.doc.version
    }

    /// Document info dictionary fields plus per-page size and rotation.
    pub fn info(&self) -> Result<DocumentInfo> {
        let pages = (1..=self.page_count())
            .map(|number| self.page_info(number))
            .collect::<Result<Vec<_>>>()?;
        Ok(DocumentInfo {
            version: self.doc.version.clone(),
            page_count: self.page_count(),
            title: self.info_field(b"Title"),
            author: self.info_field(b"Author"),
            subject: self.info_field(b"Subject"),
            keywords: self.info_field(b"Keywords"),
            creator: self.info_field(b"Creator"),
            producer: self.info_field(b"Producer"),
            pages,
        })
    }

    /// Size and rotation of one 1-based page.
    pub fn page_info(&self, page: u32) -> Result<PageInfo> {
        let page_id = page_id(&self.doc, page)?;
        let (width, height) = media_box_size(&self.doc, page_id).map_err(|error| match error {
            Error::Pdf(lopdf::Error::DictKey(_)) => Error::MissingMediaBox { page },
            other => other,
        })?;
        Ok(PageInfo {
            number: page,
            width,
            height,
            rotation: effective_rotation(&self.doc, page_id)?,
        })
    }

    /// Extract text already present in the file. `None` means every page.
    pub fn extract_text(&self, pages: Option<&[u32]>) -> Result<String> {
        let pages = match pages {
            None => (1..=self.page_count()).collect::<Vec<_>>(),
            Some(pages) => {
                require_pages(&self.doc, pages)?;
                pages.to_vec()
            }
        };
        if pages.is_empty() {
            return Ok(String::new());
        }
        Ok(self.doc.extract_text(&pages)?)
    }

    /// Keep `pages` in the given order. Duplicates clone the page object.
    ///
    /// Inherited `/MediaBox`, `/CropBox`, `/Resources`, and `/Rotate` are copied
    /// onto each page before the tree is flattened.
    pub fn select(&mut self, pages: &[u32]) -> Result<()> {
        require_pages(&self.doc, pages)?;
        materialize_all_pages(&mut self.doc)?;

        let current = self.doc.get_pages();
        let mut used = HashSet::new();
        let mut selected = Vec::with_capacity(pages.len());
        for &page in pages {
            let id = current[&page];
            let id = if used.insert(id) {
                id
            } else {
                let dict = self.doc.get_dictionary(id)?.clone();
                self.doc.add_object(dict)
            };
            selected.push(id);
        }

        rebuild_page_tree(&mut self.doc, &selected)
    }

    /// Drop `pages` and keep the remaining pages in their current order.
    pub fn delete(&mut self, pages: &[u32]) -> Result<()> {
        require_pages(&self.doc, pages)?;
        let remove: HashSet<u32> = pages.iter().copied().collect();
        let keep: Vec<u32> = (1..=self.page_count())
            .filter(|page| !remove.contains(page))
            .collect();
        if keep.is_empty() {
            return Err(Error::DeleteAllPages);
        }
        self.select(&keep)
    }

    /// Add `degrees` to the effective rotation of the given pages, or of every page.
    pub fn rotate(&mut self, degrees: i32, pages: Option<&[u32]>) -> Result<()> {
        if degrees % 90 != 0 {
            return Err(Error::InvalidRotation(degrees));
        }
        if self.page_count() == 0 {
            return Err(Error::EmptyDocument);
        }

        let targets = match pages {
            None => (1..=self.page_count()).collect::<Vec<_>>(),
            Some(pages) => {
                require_pages(&self.doc, pages)?;
                let mut unique = Vec::new();
                let mut seen = HashSet::new();
                for &page in pages {
                    if seen.insert(page) {
                        unique.push(page);
                    }
                }
                unique
            }
        };

        materialize_all_pages(&mut self.doc)?;
        for page in targets {
            let id = page_id(&self.doc, page)?;
            let current = effective_rotation(&self.doc, id)?;
            let next = normalize_rotation(current + degrees);
            self.doc
                .get_dictionary_mut(id)?
                .set("Rotate", i64::from(next));
        }
        Ok(())
    }

    /// Concatenate documents into one page tree.
    pub fn merge(documents: impl IntoIterator<Item = Pdf>) -> Result<Self> {
        let mut documents: Vec<Pdf> = documents.into_iter().collect();
        if documents.is_empty() {
            return Err(Error::EmptyMerge);
        }
        if documents.len() == 1 {
            return Ok(documents.remove(0));
        }

        let mut merged = documents.remove(0);
        materialize_all_pages(&mut merged.doc)?;
        let mut page_ids: Vec<_> = merged.doc.get_pages().into_values().collect();

        for mut next in documents {
            materialize_all_pages(&mut next.doc)?;
            next.doc.renumber_objects_with(merged.doc.max_id + 1);
            merged.doc.max_id = merged.doc.max_id.max(next.doc.max_id);
            page_ids.extend(next.doc.get_pages().into_values());
            if next.doc.version > merged.doc.version {
                merged.doc.version = next.doc.version.clone();
            }
            merged.doc.objects.extend(next.doc.objects);
        }

        rebuild_page_tree(&mut merged.doc, &page_ids)?;
        Ok(merged)
    }

    /// Split into one document per page.
    pub fn split(&self) -> Result<Vec<Pdf>> {
        if self.page_count() == 0 {
            return Err(Error::EmptyDocument);
        }
        (1..=self.page_count())
            .map(|page| {
                let mut pdf = self.clone();
                pdf.select(&[page])?;
                Ok(pdf)
            })
            .collect()
    }

    fn info_field(&self, key: &[u8]) -> Option<String> {
        let info = self.doc.trailer.get(b"Info").ok()?;
        let (_, info) = self.doc.dereference(info).ok()?;
        let dict = info.as_dict().ok()?;
        let value = dict.get(key).ok()?;
        let (_, value) = self.doc.dereference(value).ok()?;
        decode_text_string(value)
            .ok()
            .filter(|text| !text.is_empty())
    }
}

#[cfg(test)]
impl Pdf {
    pub(crate) fn from_fixture(doc: Document) -> Self {
        Self { doc }
    }
}
