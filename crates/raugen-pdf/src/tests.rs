use lopdf::content::{Content, Operation};
use lopdf::{
    Document, EncryptionState, EncryptionVersion, Object, Permissions, Stream, dictionary,
};

use crate::{Error, Pdf, parse_page_spec};

fn page_document(texts: &[&str], media_width: i64, inherit_media_box: bool) -> Document {
    let mut doc = Document::with_version("1.5");
    doc.trailer.set(
        "ID",
        Object::Array(vec![
            Object::string_literal(b"0123456789abcdef"),
            Object::string_literal(b"fedcba9876543210"),
        ]),
    );

    let pages_id = doc.new_object_id();
    let font_id = doc.add_object(dictionary! {
        "Type" => "Font",
        "Subtype" => "Type1",
        "BaseFont" => "Courier",
    });
    let resources_id = doc.add_object(dictionary! {
        "Font" => dictionary! {
            "F1" => font_id,
        },
    });

    let kids: Vec<Object> = texts
        .iter()
        .map(|text| {
            let content = Content {
                operations: vec![
                    Operation::new("BT", vec![]),
                    Operation::new("Tf", vec!["F1".into(), 12.into()]),
                    Operation::new("Td", vec![72.into(), 720.into()]),
                    Operation::new("Tj", vec![Object::string_literal(*text)]),
                    Operation::new("ET", vec![]),
                ],
            };
            let content_id = doc.add_object(Stream::new(dictionary! {}, content.encode().unwrap()));
            let mut page = dictionary! {
                "Type" => "Page",
                "Parent" => pages_id,
                "Contents" => content_id,
            };
            if !inherit_media_box {
                page.set(
                    "MediaBox",
                    vec![0.into(), 0.into(), media_width.into(), 842.into()],
                );
                page.set("Resources", resources_id);
            }
            Object::Reference(doc.add_object(page))
        })
        .collect();

    let mut pages = dictionary! {
        "Type" => "Pages",
        "Kids" => kids,
        "Count" => texts.len() as i64,
    };
    if inherit_media_box {
        pages.set(
            "MediaBox",
            vec![0.into(), 0.into(), media_width.into(), 842.into()],
        );
        pages.set("Resources", resources_id);
        pages.set("Rotate", 90);
    }
    doc.objects.insert(pages_id, Object::Dictionary(pages));

    let catalog_id = doc.add_object(dictionary! {
        "Type" => "Catalog",
        "Pages" => pages_id,
    });
    doc.trailer.set("Root", catalog_id);

    let info_id = doc.add_object(dictionary! {
        "Title" => Object::string_literal("Fixture"),
        "Producer" => Object::string_literal("raugen-pdf tests"),
    });
    doc.trailer.set("Info", info_id);
    doc
}

fn pdf_from(texts: &[&str]) -> Pdf {
    Pdf::from_fixture(page_document(texts, 595, false))
}

fn page_texts(pdf: &Pdf) -> Vec<String> {
    (1..=pdf.page_count())
        .map(|page| pdf.extract_text(Some(&[page])).unwrap().trim().to_string())
        .collect()
}

fn reload(pdf: &Pdf) -> Pdf {
    Pdf::from_bytes(&pdf.to_bytes().unwrap()).unwrap()
}

#[test]
fn parse_page_spec_supports_lists_and_ranges() {
    assert_eq!(parse_page_spec("1,3-5,2").unwrap(), vec![1, 3, 4, 5, 2]);
    assert_eq!(parse_page_spec("5-3").unwrap(), vec![5, 4, 3]);
    assert_eq!(parse_page_spec(" 2 , 2 ").unwrap(), vec![2, 2]);
    assert!(matches!(
        parse_page_spec("0"),
        Err(Error::InvalidPageSpec(_))
    ));
    assert!(matches!(
        parse_page_spec(""),
        Err(Error::InvalidPageSpec(_))
    ));
}

#[test]
fn load_save_round_trip_keeps_text() {
    let pdf = pdf_from(&["Alpha", "Beta"]);
    let reloaded = reload(&pdf);
    assert_eq!(reloaded.page_count(), 2);
    assert_eq!(page_texts(&reloaded), vec!["Alpha", "Beta"]);
    let info = reloaded.info().unwrap();
    assert_eq!(info.title.as_deref(), Some("Fixture"));
    assert_eq!(info.pages[0].width, 595.0);
    assert_eq!(info.pages[0].height, 842.0);
}

#[test]
fn select_reorders_pages() {
    let mut pdf = pdf_from(&["One", "Two", "Three"]);
    pdf.select(&[3, 1, 2]).unwrap();
    let reloaded = reload(&pdf);
    assert_eq!(page_texts(&reloaded), vec!["Three", "One", "Two"]);
}

#[test]
fn select_duplicates_clone_page_objects() {
    let mut pdf = pdf_from(&["One", "Two"]);
    pdf.select(&[1, 1, 2]).unwrap();
    let bytes = pdf.to_bytes().unwrap();
    let doc = Document::load_mem(&bytes).unwrap();
    let pages = doc.get_pages();
    assert_eq!(pages.len(), 3);
    assert_ne!(pages[&1], pages[&2]);
    let reloaded = Pdf::from_bytes(&bytes).unwrap();
    assert_eq!(page_texts(&reloaded), vec!["One", "One", "Two"]);
}

#[test]
fn delete_removes_pages() {
    let mut pdf = pdf_from(&["One", "Two", "Three"]);
    pdf.delete(&[2]).unwrap();
    assert_eq!(page_texts(&reload(&pdf)), vec!["One", "Three"]);
}

#[test]
fn delete_all_pages_is_rejected() {
    let mut pdf = pdf_from(&["One"]);
    assert!(matches!(pdf.delete(&[1]), Err(Error::DeleteAllPages)));
}

#[test]
fn rotate_applies_to_effective_rotation() {
    let mut pdf = Pdf::from_fixture(page_document(&["One", "Two"], 595, true));
    assert_eq!(pdf.page_info(1).unwrap().rotation, 90);
    pdf.rotate(90, Some(&[1])).unwrap();
    let reloaded = reload(&pdf);
    assert_eq!(reloaded.page_info(1).unwrap().rotation, 180);
    assert_eq!(reloaded.page_info(2).unwrap().rotation, 90);
}

#[test]
fn rotate_rejects_non_multiples_of_90() {
    let mut pdf = pdf_from(&["One"]);
    assert!(matches!(
        pdf.rotate(45, None),
        Err(Error::InvalidRotation(45))
    ));
}

#[test]
fn merge_materializes_inherited_media_box() {
    let first = Pdf::from_fixture(page_document(&["Left"], 300, true));
    let second = Pdf::from_fixture(page_document(&["Right"], 600, true));
    let merged = Pdf::merge([first, second]).unwrap();
    let reloaded = reload(&merged);
    assert_eq!(reloaded.page_count(), 2);
    assert_eq!(page_texts(&reloaded), vec!["Left", "Right"]);
    assert_eq!(reloaded.page_info(1).unwrap().width, 300.0);
    assert_eq!(reloaded.page_info(2).unwrap().width, 600.0);
    assert_eq!(reloaded.page_info(1).unwrap().rotation, 90);
    assert_eq!(reloaded.page_info(2).unwrap().rotation, 90);

    let doc = Document::load_mem(&reloaded.to_bytes().unwrap()).unwrap();
    for page_id in doc.get_pages().into_values() {
        let page = doc.get_dictionary(page_id).unwrap();
        assert!(page.has(b"MediaBox"));
        assert!(page.has(b"Resources"));
        assert!(page.has(b"Rotate"));
    }
}

#[test]
fn split_writes_one_document_per_page() {
    let pdf = pdf_from(&["One", "Two", "Three"]);
    let parts = pdf.split().unwrap();
    assert_eq!(parts.len(), 3);
    assert_eq!(page_texts(&reload(&parts[0])), vec!["One"]);
    assert_eq!(page_texts(&reload(&parts[1])), vec!["Two"]);
    assert_eq!(page_texts(&reload(&parts[2])), vec!["Three"]);
}

#[test]
fn out_of_range_pages_are_rejected() {
    let mut pdf = pdf_from(&["One", "Two"]);
    assert!(matches!(
        pdf.select(&[3]),
        Err(Error::PageOutOfRange {
            page: 3,
            page_count: 2
        })
    ));
    assert!(matches!(
        pdf.extract_text(Some(&[0])),
        Err(Error::PageOutOfRange {
            page: 0,
            page_count: 2
        })
    ));
    assert!(matches!(pdf.select(&[]), Err(Error::EmptySelection)));
}

#[test]
fn encrypted_files_are_refused() {
    let mut doc = page_document(&["Secret"], 595, false);
    let state = EncryptionState::try_from(EncryptionVersion::V2 {
        document: &doc,
        owner_password: "owner",
        user_password: "user",
        key_length: 128,
        permissions: Permissions::all(),
    })
    .unwrap();
    doc.encrypt(&state).unwrap();
    let mut bytes = Vec::new();
    doc.save_to(&mut bytes).unwrap();
    assert!(matches!(Pdf::from_bytes(&bytes), Err(Error::Encrypted)));
}

#[test]
fn select_copies_inherited_attributes_before_flattening() {
    let mut pdf = Pdf::from_fixture(page_document(&["Keep", "Drop"], 400, true));
    pdf.select(&[1]).unwrap();
    let reloaded = reload(&pdf);
    let info = reloaded.page_info(1).unwrap();
    assert_eq!(info.width, 400.0);
    assert_eq!(info.rotation, 90);
    assert_eq!(page_texts(&reloaded), vec!["Keep"]);
}
