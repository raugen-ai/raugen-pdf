use std::fs;
use std::path::{Path, PathBuf};
use std::process::ExitCode;

use clap::{Parser, Subcommand};
use raugen_pdf::{Pdf, parse_page_spec};

#[derive(Parser)]
#[command(
    name = "raugen-pdf",
    version,
    about = "Page-level PDF operations: info, text, merge, select, delete, rotate, and split."
)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Print document metadata and per-page size.
    Info {
        /// Input PDF.
        input: PathBuf,
    },
    /// Extract text already present in the file.
    Text {
        /// Input PDF.
        input: PathBuf,
        /// Pages to extract, for example `1,3-5`. Default: every page.
        #[arg(long)]
        pages: Option<String>,
    },
    /// Concatenate PDFs into one file.
    Merge {
        /// Output PDF.
        #[arg(short, long)]
        output: PathBuf,
        /// Input PDFs, in order.
        #[arg(required = true)]
        inputs: Vec<PathBuf>,
    },
    /// Keep pages in the given order. Duplicates are allowed.
    Select {
        /// Output PDF.
        #[arg(short, long)]
        output: PathBuf,
        /// Input PDF.
        input: PathBuf,
        /// Pages to keep, for example `3,1,1`.
        pages: String,
    },
    /// Remove pages.
    Delete {
        /// Output PDF.
        #[arg(short, long)]
        output: PathBuf,
        /// Input PDF.
        input: PathBuf,
        /// Pages to remove, for example `2,4-5`.
        pages: String,
    },
    /// Rotate pages by a multiple of 90 degrees.
    Rotate {
        /// Output PDF.
        #[arg(short, long)]
        output: PathBuf,
        /// Input PDF.
        input: PathBuf,
        /// Clockwise degrees: 90, 180, 270, or a negative multiple of 90.
        degrees: i32,
        /// Pages to rotate, for example `1,3-4`. Default: every page.
        #[arg(long)]
        pages: Option<String>,
    },
    /// Write one PDF per page into a directory.
    Split {
        /// Output directory.
        #[arg(short, long)]
        output: PathBuf,
        /// Input PDF.
        input: PathBuf,
    },
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();
    match cli.command {
        Command::Info { input } => {
            let pdf = Pdf::open(&input)?;
            print_info(&pdf)?;
        }
        Command::Text { input, pages } => {
            let pdf = Pdf::open(&input)?;
            let pages = parse_optional_pages(pages.as_deref())?;
            print!("{}", pdf.extract_text(pages.as_deref())?);
        }
        Command::Merge { output, inputs } => {
            let documents = inputs
                .iter()
                .map(Pdf::open)
                .collect::<Result<Vec<_>, _>>()?;
            Pdf::merge(documents)?.save(output)?;
        }
        Command::Select {
            output,
            input,
            pages,
        } => {
            let mut pdf = Pdf::open(&input)?;
            pdf.select(&parse_page_spec(&pages)?)?;
            pdf.save(output)?;
        }
        Command::Delete {
            output,
            input,
            pages,
        } => {
            let mut pdf = Pdf::open(&input)?;
            pdf.delete(&parse_page_spec(&pages)?)?;
            pdf.save(output)?;
        }
        Command::Rotate {
            output,
            input,
            degrees,
            pages,
        } => {
            let mut pdf = Pdf::open(&input)?;
            let pages = parse_optional_pages(pages.as_deref())?;
            pdf.rotate(degrees, pages.as_deref())?;
            pdf.save(output)?;
        }
        Command::Split { output, input } => {
            split_to_dir(&Pdf::open(&input)?, &output)?;
        }
    }
    Ok(())
}

fn parse_optional_pages(spec: Option<&str>) -> Result<Option<Vec<u32>>, raugen_pdf::Error> {
    spec.map(parse_page_spec).transpose()
}

fn print_info(pdf: &Pdf) -> Result<(), raugen_pdf::Error> {
    let info = pdf.info()?;
    println!("version: {}", info.version);
    println!("pages: {}", info.page_count);
    print_optional("title", info.title.as_deref());
    print_optional("author", info.author.as_deref());
    print_optional("subject", info.subject.as_deref());
    print_optional("keywords", info.keywords.as_deref());
    print_optional("creator", info.creator.as_deref());
    print_optional("producer", info.producer.as_deref());
    for page in info.pages {
        println!(
            "page {}: {:.2} x {:.2}, rotation {}",
            page.number, page.width, page.height, page.rotation
        );
    }
    Ok(())
}

fn print_optional(label: &str, value: Option<&str>) {
    if let Some(value) = value {
        println!("{label}: {value}");
    }
}

fn split_to_dir(pdf: &Pdf, output: &Path) -> Result<(), Box<dyn std::error::Error>> {
    fs::create_dir_all(output)?;
    let stem_width = pdf.page_count().to_string().len().max(3);
    for (index, part) in pdf.split()?.into_iter().enumerate() {
        let name = format!("page-{:0width$}.pdf", index + 1, width = stem_width);
        part.save(output.join(name))?;
    }
    Ok(())
}
