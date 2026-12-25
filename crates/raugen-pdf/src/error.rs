use thiserror::Error;

/// Errors returned by raugen-pdf.
#[derive(Debug, Error)]
pub enum Error {
    /// Filesystem or other I/O failure.
    #[error("{0}")]
    Io(#[from] std::io::Error),

    /// The PDF object model rejected the file or an operation.
    #[error("{0}")]
    Pdf(#[from] lopdf::Error),

    /// Encrypted files are refused in v1.
    #[error("encrypted PDFs are not supported")]
    Encrypted,

    /// The document has no pages.
    #[error("document has no pages")]
    EmptyDocument,

    /// A 1-based page number is outside the document.
    #[error("page {page} is out of range (document has {page_count} pages)")]
    PageOutOfRange { page: u32, page_count: u32 },

    /// A page list was empty.
    #[error("page selection is empty")]
    EmptySelection,

    /// Rotation must be a multiple of 90 degrees.
    #[error("rotation must be a multiple of 90 degrees, got {0}")]
    InvalidRotation(i32),

    /// A page specification string could not be parsed.
    #[error("invalid page specification: {0}")]
    InvalidPageSpec(String),

    /// Merge was called with no documents.
    #[error("merge requires at least one document")]
    EmptyMerge,

    /// Delete would remove every page.
    #[error("cannot delete every page")]
    DeleteAllPages,

    /// A required page attribute is missing after inheritance is resolved.
    #[error("page {page} is missing a MediaBox")]
    MissingMediaBox { page: u32 },
}

/// Result type used by raugen-pdf.
pub type Result<T> = std::result::Result<T, Error>;
