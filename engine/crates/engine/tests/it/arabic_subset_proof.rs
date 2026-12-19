//! Proof that an Arabic paragraph set in a stripped subset becomes editable once the app imports
//! the full face and names it as the paragraph's font.
//!
//! The fixture is built by `tests/data/arabic_subset_fixture.py` from the app's own Cairo Bold: a
//! subset holding only the text's glyphs, GSUB and GPOS stripped, the family name anonymised to
//! "10" — the shape a PowerPoint export has, and the shape the editor refuses to shape Arabic out
//! of. The test runs the app's two calls in order (text_font_import, then text_edit with
//! font_resource) and renders the page before and after.
//!
//! Needs the bundled faces (`CRAFT_FONTS_DIR`) and the fixture:
//!
//! ```text
//! CRAFT_FONTS_DIR=engine/fonts-craft ARABIC_SUBSET_PDF=target/proof/arabic-subset.pdf \
//!   cargo test -p pdfcraft-engine --test it arabic_subset_proof -- --nocapture
//! ```
use pdfcraft_engine::{BlockStyle, Edit, Session};
use pdfcraft_render::{PageRenderer, RenderRequest};
use std::path::{Path, PathBuf};
use std::sync::Arc;

/// The text the fixture is set in, and the text the edit puts there: an extra mark and digits,
/// so shaping, marks and a mixed direction all have to survive.
const BEFORE: &str = "سَلَام عَلَيْكُم";
const AFTER: &str = "سَلَامٌ عَلَيْكُم ١٢٣";

fn proof_dir() -> PathBuf {
    let dir = PathBuf::from(std::env::var("PROOF_DIR").unwrap_or_else(|_| "target/proof".into()));
    std::fs::create_dir_all(&dir).expect("proof dir");
    dir
}

fn fixture() -> Option<Arc<Vec<u8>>> {
    let path = std::env::var("ARABIC_SUBSET_PDF").ok()?;
    Some(Arc::new(std::fs::read(&path).unwrap_or_else(|e| panic!("read {path}: {e}"))))
}

/// The page as a PPM (P6): this test binary has no image crate, and the workflow turns it into a
/// PNG. Premultiplied RGBA is composited over white, the way a page is shown.
fn render(bytes: Arc<Vec<u8>>, path: &Path) {
    let mut renderer = PageRenderer::new(bytes, Default::default());
    let page = renderer.render(RenderRequest { page: 0, scale: 3.0, ..Default::default() });
    assert!(page.error.is_none(), "{:?}", page.error);
    let mut out = format!("P6\n{} {}\n255\n", page.width, page.height).into_bytes();
    for px in page.rgba.chunks_exact(4) {
        let a = u32::from(px[3]);
        for c in &px[..3] {
            out.push((u32::from(*c) + 255 * (255 - a) / 255).min(255) as u8);
        }
    }
    std::fs::write(path, out).expect("ppm");
    println!("rendered {} ({}x{})", path.display(), page.width, page.height);
}

#[test]
fn arabic_subset_proof() {
    // A plain `cargo test` has neither the fixture nor the bundled faces: skip, as the document
    // font tests do, rather than fail a run that never meant to prove this.
    let Some(original) = fixture() else {
        eprintln!("set ARABIC_SUBSET_PDF to the fixture to run this proof");
        return;
    };
    if pdfcraft_fonts::embedding::matching_faces("Cairo").is_empty() {
        eprintln!("set CRAFT_FONTS_DIR to a checkout with the bundled Cairo to run this proof");
        return;
    }
    let dir = proof_dir();
    render(original.clone(), &dir.join("before.ppm"));

    let mut s = Session::new();
    let id = s.open("arabic-subset.pdf", None, original, None).expect("open fixture");

    // The paragraph is one run of Arabic, and its family is the anonymised "10".
    let blocks = s.get(id).unwrap().text_blocks(0);
    assert_eq!(blocks.len(), 1, "the fixture holds one paragraph");
    let text = blocks[0].editor_text.clone();
    println!("paragraph: {} chars, font {:?}, text matches the fixture: {}", text.chars().count(), blocks[0].base_font, text == BEFORE);
    assert_eq!(text, BEFORE, "the fixture's own text reads back");

    // 1) Without the full face the engine refuses, which is the message he saw in the app.
    let refusal = s.apply(id, Edit::EditTextBlock { page: 0, block: 0, text: AFTER.into(), style: BlockStyle::default() });
    let message = refusal.expect_err("the stripped subset cannot shape Arabic").to_string();
    println!("refused with: {message}");
    assert!(
        message.contains("complex text needs the complete source TrueType/OpenType face"),
        "unexpected refusal: {message}"
    );

    // 2) The app's import: the bundled full Cairo Bold, registered on the page.
    let bold = pdfcraft_fonts::embedding::matching_faces("Cairo")
        .into_iter()
        .find(|f| f.style == "Bold")
        .expect("the bundled Cairo Bold is in this build");
    let bytes = bold.bytes.to_vec();
    s.apply(id, Edit::RegisterTextFont { page: 0, bytes: Arc::new(bytes.clone()) }).expect("import Cairo Bold");
    let resource = s
        .get(id)
        .unwrap()
        .text_editor_fonts(0)
        .into_iter()
        .find(|f| f.bytes == bytes)
        .expect("the imported face is a page font")
        .resource;
    println!("imported as {resource}");

    // 3) The app's edit: the same paragraph, the same face named, new text.
    let style = BlockStyle { resource: Some(resource.clone()), ..Default::default() };
    s.apply(id, Edit::EditTextBlock { page: 0, block: 0, text: AFTER.into(), style: style.clone() }).expect("edit with the full face");

    let lines = s.get(id).unwrap().text_lines(0);
    let drawn: String = lines.iter().map(|l| l.text.as_str()).collect();
    println!("after the edit the page reads: {drawn}");
    assert_eq!(drawn, AFTER, "the edit landed");
    assert!(lines.iter().all(|l| l.base_font.contains("Cairo")), "the paragraph is set in Cairo: {:?}", lines.first().map(|l| l.base_font.clone()));

    // 4) Saved, reopened, still editable and still the same text.
    let saved = s.save_bytes(id).expect("save");
    std::fs::write(dir.join("edited.pdf"), &saved).expect("write the edited pdf");
    render(Arc::new(saved.clone()), &dir.join("after.ppm"));

    let re = s.open("edited.pdf", None, Arc::new(saved), None).expect("reopen");
    let again = s.get(re).unwrap().text_blocks(0)[0].editor_text.clone();
    println!("after save and reopen: {again}");
    assert_eq!(again, AFTER, "the text survived the save");

    // And a second edit in the reopened document needs no import at all.
    s.apply(re, Edit::EditTextBlock { page: 0, block: 0, text: BEFORE.into(), style }).expect("second edit");
    assert_eq!(s.get(re).unwrap().text_blocks(0)[0].editor_text, BEFORE);
    println!("second edit on the saved file: ok");
}
