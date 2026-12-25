use std::fs;
use std::path::PathBuf;
use std::process::Command;

use lopdf::content::{Content, Operation};
use lopdf::{Document, Object, Stream, dictionary};

fn bin() -> PathBuf {
    PathBuf::from(env!("CARGO_BIN_EXE_raugen-pdf"))
}

fn write_fixture(path: &std::path::Path, texts: &[&str]) {
    let mut doc = Document::with_version("1.5");
    let pages_id = doc.new_object_id();
    let font_id = doc.add_object(dictionary! {
        "Type" => "Font",
        "Subtype" => "Type1",
        "BaseFont" => "Courier",
    });
    let resources_id = doc.add_object(dictionary! {
        "Font" => dictionary! { "F1" => font_id },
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
            Object::Reference(doc.add_object(dictionary! {
                "Type" => "Page",
                "Parent" => pages_id,
                "Contents" => content_id,
                "Resources" => resources_id,
                "MediaBox" => vec![0.into(), 0.into(), 595.into(), 842.into()],
            }))
        })
        .collect();
    doc.objects.insert(
        pages_id,
        Object::Dictionary(dictionary! {
            "Type" => "Pages",
            "Kids" => kids,
            "Count" => texts.len() as i64,
        }),
    );
    let catalog_id = doc.add_object(dictionary! {
        "Type" => "Catalog",
        "Pages" => pages_id,
    });
    doc.trailer.set("Root", catalog_id);
    doc.save(path).unwrap();
}

#[test]
fn cli_select_rotate_and_info() {
    let dir = std::env::temp_dir().join(format!("raugen-pdf-cli-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).unwrap();
    let input = dir.join("in.pdf");
    let selected = dir.join("selected.pdf");
    let rotated = dir.join("rotated.pdf");
    write_fixture(&input, &["One", "Two", "Three"]);

    let status = Command::new(bin())
        .args([
            "select",
            "-o",
            selected.to_str().unwrap(),
            input.to_str().unwrap(),
            "3,1",
        ])
        .status()
        .unwrap();
    assert!(status.success());

    let info = Command::new(bin())
        .args(["info", selected.to_str().unwrap()])
        .output()
        .unwrap();
    assert!(info.status.success());
    let stdout = String::from_utf8_lossy(&info.stdout);
    assert!(stdout.contains("pages: 2"));

    let text = Command::new(bin())
        .args(["text", selected.to_str().unwrap()])
        .output()
        .unwrap();
    assert!(text.status.success());
    let extracted = String::from_utf8_lossy(&text.stdout);
    assert!(extracted.contains("Three"));
    assert!(extracted.contains("One"));
    assert!(!extracted.contains("Two"));

    let status = Command::new(bin())
        .args([
            "rotate",
            "-o",
            rotated.to_str().unwrap(),
            selected.to_str().unwrap(),
            "90",
            "--pages",
            "1",
        ])
        .status()
        .unwrap();
    assert!(status.success());

    let info = Command::new(bin())
        .args(["info", rotated.to_str().unwrap()])
        .output()
        .unwrap();
    let stdout = String::from_utf8_lossy(&info.stdout);
    assert!(stdout.contains("page 1: 595.00 x 842.00, rotation 90"));
    assert!(stdout.contains("page 2: 595.00 x 842.00, rotation 0"));

    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn cli_merge_delete_and_split() {
    let dir = std::env::temp_dir().join(format!("raugen-pdf-cli-merge-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).unwrap();
    let first = dir.join("a.pdf");
    let second = dir.join("b.pdf");
    let merged = dir.join("merged.pdf");
    let deleted = dir.join("deleted.pdf");
    let split_dir = dir.join("pages");
    write_fixture(&first, &["Left"]);
    write_fixture(&second, &["Right", "Tail"]);

    let status = Command::new(bin())
        .args([
            "merge",
            "-o",
            merged.to_str().unwrap(),
            first.to_str().unwrap(),
            second.to_str().unwrap(),
        ])
        .status()
        .unwrap();
    assert!(status.success());

    let text = Command::new(bin())
        .args(["text", merged.to_str().unwrap()])
        .output()
        .unwrap();
    let extracted = String::from_utf8_lossy(&text.stdout);
    assert!(extracted.contains("Left"));
    assert!(extracted.contains("Right"));
    assert!(extracted.contains("Tail"));

    let status = Command::new(bin())
        .args([
            "delete",
            "-o",
            deleted.to_str().unwrap(),
            merged.to_str().unwrap(),
            "2",
        ])
        .status()
        .unwrap();
    assert!(status.success());

    let text = Command::new(bin())
        .args(["text", deleted.to_str().unwrap()])
        .output()
        .unwrap();
    let extracted = String::from_utf8_lossy(&text.stdout);
    assert!(extracted.contains("Left"));
    assert!(!extracted.contains("Right"));
    assert!(extracted.contains("Tail"));

    let status = Command::new(bin())
        .args([
            "split",
            "-o",
            split_dir.to_str().unwrap(),
            deleted.to_str().unwrap(),
        ])
        .status()
        .unwrap();
    assert!(status.success());
    assert!(split_dir.join("page-001.pdf").exists());
    assert!(split_dir.join("page-002.pdf").exists());

    let text = Command::new(bin())
        .args(["text", split_dir.join("page-002.pdf").to_str().unwrap()])
        .output()
        .unwrap();
    assert!(String::from_utf8_lossy(&text.stdout).contains("Tail"));

    let _ = fs::remove_dir_all(&dir);
}
