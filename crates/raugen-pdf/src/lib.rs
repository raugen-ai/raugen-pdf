//! Page-level PDF operations on top of lopdf.
//!
//! Page numbers are 1-based. Encrypted files are refused. OCR, rendering, and
//! drawing are out of scope.

mod error;
mod pages;
mod pdf;

pub use error::{Error, Result};
pub use pages::parse_page_spec;
pub use pdf::{DocumentInfo, PageInfo, Pdf};

#[cfg(test)]
mod tests;
