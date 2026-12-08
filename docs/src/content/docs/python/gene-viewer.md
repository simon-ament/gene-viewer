---
title: GeneViewer
description: Load genomic data and turn it into gene visualizations.
sidebar:
  order: 1
---

The `GeneViewer` class collects data on your genes from common file formats and turns it into one visualization per gene. These can be [plotted in Jupyter](#plotting-in-jupyter) or [saved](#saving-visualizations) as [JSON files](/json/gene) for the [`<gene-viewer />`](/web-component/gene-viewer) web component.

A typical workflow has four steps:

1. [Create](#creating-a-geneviewer) a `GeneViewer`.
2. [Load data](#loading-data): regions, sequences, probes, and custom tracks.
3. Optionally [process](#processing-data) the data.
4. [Plot](#plotting-in-jupyter) or [save](#saving-visualizations) the result.

## Creating a `GeneViewer`

```py
from gene_viewer import GeneViewer

viewer = GeneViewer(
    "homo_sapiens",
    genes_without_probes="visualize",
    species="Homo sapiens",
    source="NCBI",
)
```

All arguments are optional:

| Argument | Default | Description |
| --- | --- | --- |
| `viewer_id: str` | random ID | Name of this set of visualizations. The web component uses it to request genes, see [`viewerId`](/web-component/gene-viewer#properties). |
| `gene_list: list[str]` | `None` | Only save these genes. Overrides `genes_without_probes`. |
| `genes_without_probes` | `"ignore"` | What to do with genes that have no [probes](/json/probes) (see below). |
| `species: str` | `None` | Species shown alongside the gene. |
| `source: str` | `None` | Source of the data (e.g. an annotation release). |

`genes_without_probes` takes one of three values:

- `"ignore"`: Only genes with probes are saved.
- `"cache"`: Only genes with probes are visualized, but all other genes are prepared and stored in the [cache](#saving-visualizations). Later `GeneViewer`s that use the same input files can then reuse them and save faster.
- `"visualize"`: All genes are visualized.

`gene_list` and `genes_without_probes` only affect [saving](#saving-visualizations), not plotting.

## Loading data

A gene visualization combines four kinds of data:

- **Regions**: exons, introns, UTRs, etc., grouped by transcript. Regions also define **where each gene is located**, so at least one regions source is required.
- **Sequences**: the reference DNA sequence, shown when zoomed in.
- **Probes**: for example oligonucleotides, grouped into probe sets.
- **Tracks**: any additional named rows of features, e.g. restriction sites or conservation scores.

All positions are 1-based and inclusive, like in GTF files and genome browsers.

The following methods are available on every `GeneViewer`. You can use several of them, for example two GTF files, and their data is combined.

### Regions

- `load_regions_GTF(gtf_file_path, region_types=["intron", "exon"], gene_id_attribute="gene_id")`: Loads regions from a [GTF file](https://genome.ucsc.edu/FAQ/FAQformat.html#format4). Each line must have a `transcript_id` attribute and a gene ID attribute (`gene_id` by default). Only lines whose feature type (3rd column) is in `region_types` are used.
- `load_regions_ODTFasta(odt_fasta_file_path, region_types=["intron", "exon"])`: Loads regions from a Fasta file with headers in the [format used by the Oligo Designer Toolsuite](https://oligo-designer-toolsuite.readthedocs.io/en/latest/_getting_started/_tutorials/2-oligo-database.html#Input-Requirements-for-FASTA-Files) (ODT). Include `"gene"` entries if possible. Otherwise, gene locations are inferred from the other regions.

### Sequences

- `load_sequences_Fasta(fasta_file_path)`: Loads the sequence of each gene from a genome [Fasta file](https://www.ncbi.nlm.nih.gov/genbank/fastaformat/). The first word of each header must match the sequence ID (e.g. chromosome) used in the regions source.
- `load_sequences_ODTFasta(odt_fasta_file_path, region_types=["intron", "exon"])`: Loads sequences from an ODT Fasta file. Only entries whose region type is in `region_types` are used.

### Probes

- `add_probe(gene_id, probeset_id, probe)`: Adds a single probe to a probe set of a gene. `probe` is a `dict` in the [probe format](/json/probes).

```py
viewer.add_probe(
    "AARS1",
    "Probe set 1",
    {
        "id": "AARS1::12425",
        "start": 70270263,
        "end": 70270290,
        "transcript_ids": ["NM_001605.3"],
        "locations": None,
        "metadata": {"GC_content": "57.14"},
    },
)
```

### Tracks

Each track has a `track_name` that is shown as its label. Loading several files with the same `track_name` merges them into one track.

- `load_track_BED(bed_file_path, track_name, opacity_from_score=False, max_score=1000.0)`: Loads features from a [BED file](https://genome.ucsc.edu/FAQ/FAQformat.html#format1). Features are colored by their `itemRgb` column.
- `load_track_GTF(gtf_file_path, track_name, feature_types=None, opacity_from_score=False, max_score=1000.0, gene_id_attribute="gene_id")`: Loads features from a GTF file. Use `feature_types` to keep only some feature types.

With `opacity_from_score=True`, a feature's opacity is its score divided by `max_score`, so low-scoring features appear lighter.

### Custom loaders

Other file formats can be supported by writing your own loader and adding it with `add_regions_loader`, `add_sequences_loader`, or `add_track_loader(loader, track_name)`. See [RegionsLoader](/python/regions-loader), [SequencesLoader](/python/sequences-loader), and [TrackLoader](/python/track-loader).

## Processing data

Input files are often more detailed than needed, or not detailed enough. Processors modify the loaded data of each gene before it is visualized. They run in the order they were added.

- `merge_exon_junctions()`: ODT Fasta files often contain `exonexonjunction` regions, which only cover the ends of two neighbouring exons. This merges junction pieces with the same exon number into one exon.
- `fill_gaps_with_introns()`: Adds introns between the exons of each transcript. Useful when only exons were loaded.
- `restrict_to_exon_sequences()`: Keeps only the parts of the sequence that overlap an exon. This reduces storage.

```py
viewer.load_regions_ODTFasta(
    "data/regions.fna", region_types=["exon", "exonexonjunction"]
)
viewer.merge_exon_junctions().fill_gaps_with_introns()
```

Custom processors can be added with `add_processor`, see [Processor](/python/processor).

## Plotting in Jupyter

```py
viewer.plot("AARS1")
```

Shows a single gene in a Jupyter notebook, using the [`<gene-viewer-custom />`](/web-component/gene-viewer-custom) component. The component is embedded in the notebook output, so it works offline and in saved notebooks. Requires `ipython`.

## Saving visualizations

Both methods below write into a storage directory `dir` and return the folder of this viewer (`<dir>/visualizations/<viewer_id>`). Saving again with the same `viewer_id` replaces the previous visualizations.

### `save(dir)`

The default way of saving. Data from each loader and processor is compressed and stored in a shared **cache**. If several `GeneViewer`s use the same input files (for example the same human genome annotation), that data is stored only once and reused, which saves time and disk space. Cache entries are identified by the file contents and settings, so changed input files are detected automatically.

Files saved this way must be served with a [`GeneViewerServer`](/python/gene-viewer-server), which puts the pieces back together.

```text
<dir>/
├── visualizations/<viewer_id>/   one small JSON per gene, pointing into the caches
├── regions_cache/
├── sequences_cache/
├── probes_cache/
└── tracks_cache/
```

### `save_raw(dir)`

Writes one complete [JSON file](/json/gene) per gene to `<dir>/visualizations/<viewer_id>/<gene_id>.json`, without caching. Use this if you want to serve or process the files yourself, e.g. as static files or with [`<gene-viewer-custom />`](/web-component/gene-viewer-custom). `genes_without_probes="cache"` behaves like `"ignore"` here.

## Managing storage

- `retention(dir, keep_period_days=30)`: Deletes visualizations and cache entries that have not been requested from the [`GeneViewerServer`](/python/gene-viewer-server) (or saved) for more than `keep_period_days` days.
- `clear_storage(dir)`: Deletes all visualizations and cache entries in `dir`.

## Reusing a `GeneViewer`

A `GeneViewer` is either used for plotting or for saving, not both. `reset(gene_list=None, genes_without_probes="ignore")` removes all loaders, probes, and processors so that the same instance can be configured again from scratch. `viewer_id`, `species`, and `source` are kept.
