import hashlib
import json
import uuid
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from importlib.resources import files
from pathlib import Path
from typing import Literal

from gene_viewer.cache_dag import BlobWriter, DataNode, LoaderNode, ProcessorNode
from gene_viewer.helpers import _to_json
from gene_viewer.loader.probes_loader import ProbesLoaderManual
from gene_viewer.loader.regions_loader import RegionsLoader
from gene_viewer.loader.sequences_loader import SequencesLoader
from gene_viewer.loader.track_loader import TrackLoader
from gene_viewer.processor import Processor
from gene_viewer.types import GeneLocation


def require_state(*allowed_states):
    def decorator(func):
        def wrapper(self, *args, **kwargs):
            if self._state not in allowed_states:
                raise ValueError(
                    "You are trying to plot and save from the same GeneViewer, which is not supported. Please reset the GeneViewer before calling this method or create a new one."
                )
            return func(self, *args, **kwargs)

        return wrapper

    return decorator


class GeneViewer:
    def __init__(
        self,
        viewer_id: str | None = None,
        gene_list: list[str]
        | None = None,  # no effect on plotting, only affects saving
        genes_without_probes: Literal[
            "ignore", "cache", "visualize"
        ] = "ignore",  # no effect on plotting, only affects saving
        species: str | None = None,
        source: str | None = None,
    ):
        self.viewer_id = viewer_id or uuid.uuid4().hex
        self.gene_list = gene_list
        self.genes_without_probes = genes_without_probes
        self.species = species
        self.source = source

        self.regions_loaders: list[RegionsLoader] = []
        self.sequences_loaders: list[SequencesLoader] = []
        self.track_loaders: defaultdict[list[TrackLoader]] = defaultdict(list)
        self.probes_loader: ProbesLoaderManual = (
            ProbesLoaderManual()
        )  # default probe loader
        self.processors: list[Processor] = []
        self.loaders: dict[str, list] = {
            "regions": self.regions_loaders,
            "sequences": self.sequences_loaders,
            "tracks": self.track_loaders,
            "probes": [self.probes_loader],
        }

        self._indexes: dict = {}
        self._state = "initialized"

    # Regions Loaders

    def add_regions_loader(self, regions_loader: RegionsLoader):
        """Adds a regions loader to the GeneViewer."""
        self.regions_loaders.append(regions_loader)
        regions_loader.use_indexes(self._indexes)
        return self

    def load_regions_GTF(
        self,
        gtf_file_path: str,
        region_types: list[str] | None = None,
        gene_id_attribute: str | None = None,
    ):
        from gene_viewer.loader.regions_loader import RegionsLoaderGTF

        if region_types is None:
            region_types = ["intron", "exon"]

        return self.add_regions_loader(
            RegionsLoaderGTF(gtf_file_path, region_types, gene_id_attribute)
        )

    def load_regions_GFF3(
        self,
        gff3_file_path: str,
        region_types: list[str] | None = None,
        gene_id_attribute: str | None = None,
    ):
        from gene_viewer.loader.regions_loader import RegionsLoaderGFF3

        if region_types is None:
            region_types = ["intron", "exon"]

        return self.add_regions_loader(
            RegionsLoaderGFF3(gff3_file_path, gene_id_attribute, region_types)
        )

    def load_regions_ODTFasta(
        self, odt_fasta_file_path: str, region_types: list[str] | None = None
    ):
        from gene_viewer.loader.regions_loader import RegionsLoaderODTFasta

        if region_types is None:
            region_types = ["intron", "exon"]

        return self.add_regions_loader(
            RegionsLoaderODTFasta(odt_fasta_file_path, region_types)
        )

    def load_regions_Genbank(
        self, genbank_file_path: str, region_types: list[str] | None = None
    ):
        from gene_viewer.loader.regions_loader import RegionsLoaderGenbank

        if region_types is None:
            region_types = ["intron", "exon"]

        return self.add_regions_loader(
            RegionsLoaderGenbank(genbank_file_path, region_types)
        )

    # Sequences Loaders

    def add_sequences_loader(self, sequences_loader: SequencesLoader):
        """Adds a sequences loader to the GeneViewer."""
        self.sequences_loaders.append(sequences_loader)
        sequences_loader.use_indexes(self._indexes)
        return self

    def load_sequences_Fasta(self, fasta_file_path: str):
        from gene_viewer.loader.sequences_loader import SequencesLoaderFasta

        return self.add_sequences_loader(SequencesLoaderFasta(fasta_file_path))

    def load_sequences_Genbank(self, genbank_file_path: str, region_types: list[str] | None = None):
        from gene_viewer.loader.sequences_loader import SequencesLoaderGenbank

        return self.add_sequences_loader(
            SequencesLoaderGenbank(genbank_file_path, region_types)
        )

    def load_sequences_ODTFasta(
        self, odt_fasta_file_path: str, region_types: list[str] | None = None
    ):
        from gene_viewer.loader.sequences_loader import SequencesLoaderODTFasta

        if region_types is None:
            region_types = ["intron", "exon"]

        return self.add_sequences_loader(
            SequencesLoaderODTFasta(odt_fasta_file_path, region_types)
        )

    # Track Loaders

    def add_track_loader(self, track_loader: TrackLoader, track_name: str):
        """Adds a track loader to the GeneViewer."""
        self.track_loaders[track_name].append(track_loader)
        track_loader.use_indexes(self._indexes)
        return self

    def load_track_BED(
        self,
        bed_file_path: str,
        track_name: str,
        opacity_from_score: bool = False,
        max_score: float = 1000.0,
    ):
        from gene_viewer.loader.track_loader import TrackLoaderBED

        return self.add_track_loader(
            TrackLoaderBED(bed_file_path, opacity_from_score, max_score), track_name
        )

    def load_track_GTF(
        self,
        gtf_file_path: str,
        track_name: str,
        feature_types: list[str] | None = None,
        opacity_from_score: bool = False,
        max_score: float = 1000.0,
        gene_id_attribute: str = "gene_id",
    ):
        from gene_viewer.loader.track_loader import TrackLoaderGTF

        return self.add_track_loader(
            TrackLoaderGTF(
                gtf_file_path,
                feature_types,
                opacity_from_score,
                max_score,
                gene_id_attribute,
            ),
            track_name,
        )

    def load_track_GFF3(
        self,
        gff3_file_path: str,
        track_name: str,
        feature_types: list[str] | None = None,
        opacity_from_score: bool = False,
        max_score: float = 1000.0,
        gene_id_attribute: str = "ID",
    ):
        from gene_viewer.loader.track_loader import TrackLoaderGFF3

        return self.add_track_loader(
            TrackLoaderGFF3(
                gff3_file_path,
                feature_types,
                opacity_from_score,
                max_score,
                gene_id_attribute,
            ),
            track_name,
        )

    # Probes

    def add_probe(self, gene_id: str, probeset_id: str, probe):
        """Adds a probe to the GeneViewer."""
        self.probes_loader.add_probe(gene_id, probeset_id, probe)
        return self

    # Processors

    def add_processor(self, processor: Processor):
        """Adds a processor to the GeneViewer."""
        self.processors.append(processor)
        return self

    def merge_exon_junctions(self):
        from gene_viewer.processor import ProcessorExonJunctions

        return self.add_processor(ProcessorExonJunctions())

    def fill_gaps_with_introns(self):
        from gene_viewer.processor import ProcessorIntronGaps

        return self.add_processor(ProcessorIntronGaps())

    def restrict_to_exon_sequences(self):
        from gene_viewer.processor import ProcessorExonSequencesOnly

        return self.add_processor(ProcessorExonSequencesOnly())

    # Save
    @require_state("initialized", "saved")
    def save(self, dir: str):
        dir_path = Path(dir)

        def build_cache_dag():
            dag_roots = {}
            region_loader_cache_ids = [
                loader.cache_id for loader in self.regions_loaders
            ]
            for output_type, loaders in self.loaders.items():
                if output_type == "tracks":
                    cache_ids = [
                        f"{track_name}:{loader.cache_id}"
                        for track_name, track_loaders in loaders.items()
                        for loader in track_loaders
                    ]
                else:
                    cache_ids = [loader.cache_id for loader in loaders]
                dag_roots[output_type] = LoaderNode(
                    output_type, dir_path, cache_ids, region_loader_cache_ids
                )

            for processor in self.processors:
                processor_node = ProcessorNode(
                    processor, [dag_roots[input_type] for input_type in processor.input]
                )
                for output_type in processor.output:
                    dag_roots[output_type] = DataNode(
                        output_type, dir_path, processor_node
                    )
            return dag_roots

        def load_gene_locations_from_cache():
            regions_cache_metadata_path = (
                dir_path
                / "regions_cache"
                / f"{dag_roots['regions'].cache_id}"
                / "_metadata.json"
            )
            gene_locations: dict[str, list[dict]] | None = None
            if regions_cache_metadata_path.exists():
                with open(regions_cache_metadata_path, "r") as f:
                    regions_cache_metadata = json.load(f)
                    if "gene_locations" in regions_cache_metadata:
                        raw_gene_locations = regions_cache_metadata["gene_locations"]
                        gene_locations = {
                            seq_id: [
                                GeneLocation(**gene_location)
                                for gene_location in gene_locations
                            ]
                            for seq_id, gene_locations in raw_gene_locations.items()
                        }
            return gene_locations

        def determine_genes_to_process_and_visualize(all_gene_ids, genes_with_probes):
            if self.gene_list is not None:
                gene_ids_to_process = set(self.gene_list)
                gene_ids_to_visualize = set(self.gene_list)
            elif self.genes_without_probes == "ignore":
                gene_ids_to_process = genes_with_probes
                gene_ids_to_visualize = genes_with_probes
            elif self.genes_without_probes == "cache":
                gene_ids_to_process = all_gene_ids
                gene_ids_to_visualize = genes_with_probes
            elif self.genes_without_probes == "visualize":
                gene_ids_to_process = all_gene_ids
                gene_ids_to_visualize = all_gene_ids

            return gene_ids_to_process, gene_ids_to_visualize

        ### 1. Build cache DAG
        dag_roots = build_cache_dag()

        ### 2. Determine which genes need to be visualized and cached
        genes_with_probes: set[str] = (
            set(self.probes_loader.gene_list)
            if self.genes_without_probes != "visualize"
            else set()
        )

        all_gene_locations = load_gene_locations_from_cache()
        if all_gene_locations is None:
            all_gene_locations = load_gene_locations_from_loaders(
                self, genes_with_probes
            )

        all_gene_locations_by_gene = flatten_gene_locations(all_gene_locations)
        all_gene_ids: set[str] = set(all_gene_locations_by_gene.keys())

        gene_ids_to_process, gene_ids_to_visualize = (
            determine_genes_to_process_and_visualize(all_gene_ids, genes_with_probes)
        )

        gene_locations_to_process = filter_gene_locations_by_ids(
            all_gene_locations, gene_ids_to_process
        )

        ### 3. Provide gene locations to loaders that require them.
        provide_gene_locations_to_loaders(
            self, gene_ids_to_visualize, gene_locations_to_process
        )

        ### 4. Evaluate Cache DAG and write data to disk
        blob_writers = {}
        for output_type in self.loaders:
            blob_location = (
                dir_path
                / f"{output_type}_cache"
                / f"{dag_roots[output_type].cache_id}"
                / "data.blob"
            )
            blob_location.parent.mkdir(parents=True, exist_ok=True)
            blob_writers[output_type] = BlobWriter(blob_location)

        viewer_dir = create_viewer_dir(dir_path, self.viewer_id)

        # genome order keeps reads from the input files mostly sequential
        locations_to_process = sort_gene_locations(
            gene_ids_to_process, all_gene_locations_by_gene
        )
        for gene_location in locations_to_process:
            gene_id = gene_location.id

            if gene_id in gene_ids_to_visualize:
                gene = asdict(gene_location)
                gene.update(
                    species=self.species,
                    source=self.source,
                )
                for output_type in self.loaders:
                    gene[output_type] = {
                        "_ref": dag_roots[output_type].cache_id,
                    }

                self._write_json(
                    gene,
                    viewer_dir / f"{gene_id}.json",
                )

            for output_type in self.loaders:
                cache_data = dag_roots[output_type].load_gene(
                    gene_location, self.loaders, return_ref=True
                )
                if "_ref" in cache_data:
                    # If the data is cached already, we don't need to store it again
                    continue
                blob_writers[output_type].add(gene_id, _to_json(cache_data))

        for output_type in self.loaders:
            new_index_entries = blob_writers[output_type].close()
            index_location = (
                dir_path
                / f"{output_type}_cache"
                / f"{dag_roots[output_type].cache_id}"
                / "_index.json"
            )
            if index_location.exists():
                with open(index_location, "r") as f:
                    index_content = json.load(f)
                    index_content.update(new_index_entries)
            else:
                index_content = new_index_entries
            self._write_json(index_content, index_location)

            metadata_path = (
                dir_path
                / f"{output_type}_cache"
                / f"{dag_roots[output_type].cache_id}"
                / "_metadata.json"
            )
            genes_cached = set()
            if metadata_path.exists():
                with open(metadata_path, "r") as f:
                    metadata = json.load(f)
                genes_cached = set(metadata.get("genes_cached", []))

            metadata = {
                "genes_cached": list(gene_ids_to_process | genes_cached),
                "last_accessed": datetime.now().isoformat(),
            }

            if (
                output_type == "regions"
                and self.genes_without_probes != "ignore"
                and self.gene_list is None
            ):
                # either write all gene locations or don't write any (genes_without_probes ignored or gene_list provided)
                metadata["gene_locations"] = {
                    seq_id: [asdict(gene_location) for gene_location in gene_locations]
                    for seq_id, gene_locations in all_gene_locations.items()
                }

            self._write_json(metadata, metadata_path)

        self._write_json(
            {
                "gene_list": [
                    location.id
                    for location in locations_to_process
                    if location.id in gene_ids_to_visualize
                ],
                "last_accessed": datetime.now().isoformat(),
            },
            viewer_dir / "_metadata.json",
        )
        self._state = "saved"
        return viewer_dir

    @require_state("initialized", "saved")
    def save_raw(self, dir: str):
        dir_path = Path(dir)

        ### 1. Determine which genes need to be visualized.
        all_gene_locations = load_gene_locations_from_loaders(
            self, set(self.probes_loader.gene_list)
        )

        all_gene_locations_by_gene = flatten_gene_locations(all_gene_locations)
        all_gene_ids: set[str] = set(all_gene_locations_by_gene.keys())

        if self.genes_without_probes == "visualize":
            gene_ids_to_visualize: set[str] = all_gene_ids
        else:
            gene_ids_to_visualize: set[str] = set(self.probes_loader.gene_list)

        gene_locations_to_visualize = filter_gene_locations_by_ids(
            all_gene_locations, gene_ids_to_visualize
        )

        ### 2. Provide gene locations to loaders that require them.
        provide_gene_locations_to_loaders(
            self, gene_ids_to_visualize, gene_locations_to_visualize
        )

        ### 3. Generate and save raw gene data for all genes in the gene lists.
        viewer_dir = create_viewer_dir(dir_path, self.viewer_id)

        locations_to_visualize = sort_gene_locations(
            gene_ids_to_visualize, all_gene_locations_by_gene
        )
        for gene_location in locations_to_visualize:
            gene_data = self._get_gene_data(gene_location)
            gene = asdict(gene_location)
            gene.update(
                species=self.species,
                source=self.source,
                **gene_data,
            )

            for output_type in self.loaders:
                gene[output_type] = gene_data[output_type]

            self._write_json(
                gene,
                viewer_dir / f"{gene_location.id}.json",
            )

        self._write_json(
            {
                "gene_list": [location.id for location in locations_to_visualize],
                "last_accessed": datetime.now().isoformat(),
            },
            viewer_dir / "_metadata.json",
        )
        self._state = "saved"
        return viewer_dir

    @require_state("initialized", "plotted")
    def plot(self, gene_id: str):
        """Display one gene with the `gene-viewer-custom` web component."""

        def _web_component_bundle() -> str:
            """Returns the bundled `gene-viewer` web component shipped with the package."""
            bundle = files("gene_viewer").joinpath("static", "gene-viewer.bundle.js")
            if not bundle.is_file():
                raise FileNotFoundError(
                    "The gene-viewer web component bundle is missing. In a source "
                    "checkout, run `npm install && npm run build:web` in the "
                    "repository root."
                )
            return bundle.read_text(encoding="utf-8")

        def _script_json(value) -> str:
            """Serializes `value` as JSON that can be embedded safely in a script element."""
            return (
                json.dumps(value)
                .replace("<", "\\u003c")
                .replace(">", "\\u003e")
                .replace("&", "\\u0026")
            )

        try:
            from IPython.display import HTML, display
        except ImportError as error:
            raise RuntimeError(
                "GeneViewer.plot() requires IPython. Install it with "
                "`pip install ipython`."
            ) from error

        ### 1. Load gene locations from all regions loaders.
        all_gene_locations = load_gene_locations_from_loaders(
            self, set(self.probes_loader.gene_list)
        )
        all_gene_locations_by_gene = flatten_gene_locations(all_gene_locations)
        all_gene_ids: set[str] = set(all_gene_locations_by_gene.keys())

        ### 2. Provide gene locations to loaders that require them.
        provide_gene_locations_to_loaders(self, all_gene_ids, all_gene_locations)

        ### 3. Generate and raw gene data for the specified gene.
        if gene_id not in all_gene_locations_by_gene:
            raise ValueError(
                f"Gene ID '{gene_id}' not found in the loaded gene locations."
            )

        gene_location = all_gene_locations_by_gene[gene_id]

        gene = asdict(gene_location)
        gene.update(
            species=self.species,
            source=self.source,
            **self._get_gene_data(gene_location),
        )

        gene_json = _script_json(gene)
        element_id = (
            "gene-viewer-"
            + hashlib.sha256(f"{self.viewer_id}:{gene_id}".encode()).hexdigest()[:16]
        )

        # Each output embeds the bundle so it renders independently of other
        # cells. If the bundle is already loaded, it will not be loaded again.

        html = f"""
<div id="{element_id}"></div>
<script type="module">
  if (!customElements.get("gene-viewer-custom")) {{
    const source = {_script_json(_web_component_bundle())};
    const url = URL.createObjectURL(
      new Blob([source], {{ type: "text/javascript" }})
    );
    try {{
      await import(url);
    }} finally {{
      URL.revokeObjectURL(url);
    }}
  }}

  await customElements.whenDefined("gene-viewer-custom");
  const viewer = document.createElement("gene-viewer-custom");
  viewer.setGene({gene_json});
  const container = document.getElementById("{element_id}");
  container.replaceChildren(viewer);
  viewer.style.padding = "1rem";
</script>
"""
        display(HTML(html))
        self._state = "plotted"

    def retention(self, dir: str, keep_period_days: int = 30):
        """Iterates through all visualization and cache directories and removes any files that have not been accessed in the last `keep_period_days` days."""
        dir_path = Path(dir)
        target_dirs = [
            "visualizations",
            "regions_cache",
            "sequences_cache",
            "tracks_cache",
            "probes_cache",
        ]

        for target_dir in target_dirs:
            target_dir_path = dir_path / target_dir
            if target_dir_path.exists():
                for sub_dir in target_dir_path.iterdir():
                    if sub_dir.is_dir():
                        metadata_file_path = sub_dir / "_metadata.json"
                        if metadata_file_path.exists():
                            with open(metadata_file_path, "r") as f:
                                metadata = json.load(f)
                            last_accessed_str = metadata.get("last_accessed")
                            if last_accessed_str:
                                last_accessed = datetime.fromisoformat(
                                    last_accessed_str
                                )
                                if (
                                    datetime.now() - last_accessed
                                ).days >= keep_period_days:
                                    for file in sub_dir.iterdir():
                                        if file.is_file():
                                            file.unlink()
                                    sub_dir.rmdir()

    def clear_storage(self, dir: str):
        """Deletes all files in the visualizations and cache directories"""
        self.retention(dir, keep_period_days=0)

    def reset(
        self,
        gene_list: list[str] | None = None,
        genes_without_probes: Literal["ignore", "cache", "visualize"] = "ignore",
    ):
        """Resets the GeneViewer by clearing all loaders and processors."""
        self.regions_loaders.clear()
        self.sequences_loaders.clear()
        self.track_loaders.clear()
        self.probes_loader = ProbesLoaderManual()  # reset to default probe loader
        self.processors.clear()
        self.gene_list = gene_list
        self.genes_without_probes = genes_without_probes
        self._state = "initialized"
        self._indexes.clear()

    # Helpers

    def _get_gene_data(self, gene: GeneLocation):
        """Retrieves the gene data for a specific gene ID, using only the required inputs and processors"""
        gene_data = {}

        for data_type in self.loaders:
            if data_type == "sequences":
                gene_data[data_type] = [
                    item
                    for loader in self.sequences_loaders
                    for item in loader.load_gene(gene)
                ]
            elif data_type == "tracks":
                gene_data[data_type] = defaultdict(list)
                for track_name, loaders in self.track_loaders.items():
                    for loader in loaders:
                        loaded_data = loader.load_gene(gene)
                        for item in loaded_data:
                            gene_data[data_type][track_name].append(item)
            else:
                gene_data[data_type] = defaultdict(list)
                for loader in self.loaders[data_type]:
                    loaded_data = loader.load_gene(gene)
                    for key, value in loaded_data.items():
                        gene_data[data_type][key].extend(value)

        for processor in self.processors:
            new_gene_data = processor.process(gene_data)
            for data_type in processor.output:
                gene_data[data_type] = new_gene_data[data_type]

        return gene_data

    def _write_json(self, data, file_path: Path):
        """Writes data as compact JSON. The parent directory must already exist."""
        with open(file_path, "wb") as f:
            f.write(_to_json(data))


def load_gene_locations_from_loaders(viewer, genes_with_probes: set):
    """Loads gene locations from all regions loaders and combines them into a single dictionary."""
    gene_locations = defaultdict(list)
    genes_seen = set()

    for loader in viewer.regions_loaders:
        if viewer.gene_list is not None:
            loader.limit_to_genes(set(viewer.gene_list))
        elif viewer.genes_without_probes == "ignore":
            loader.limit_to_genes(genes_with_probes)

        for locations in loader.gene_locations.values():
            for location in locations:
                if location.id not in genes_seen:
                    genes_seen.add(location.id)
                    gene_locations[location.seq_id].append(location)
    return gene_locations


def flatten_gene_locations(gene_locations):
    """Flattens a dictionary of gene locations into a single dictionary keyed by gene ID."""
    gene_locations_flattened = {}
    for locations in gene_locations.values():
        for location in locations:
            gene_locations_flattened[location.id] = location
    return gene_locations_flattened


def sort_gene_locations(
    gene_ids: set[str], gene_locations_by_gene: dict[str, GeneLocation]
) -> list[GeneLocation]:
    """Returns a list of the gene locations sorted by sequence and position"""
    locations = [
        gene_locations_by_gene[gene_id]
        for gene_id in gene_ids
        if gene_id in gene_locations_by_gene
    ]
    return sorted(
        locations, key=lambda location: (location.seq_id, location.start, location.id)
    )


def filter_gene_locations_by_ids(gene_locations, gene_ids):
    """Filters a dictionary of gene locations to only include those with IDs in the provided set."""
    filtered_gene_locations = defaultdict(list)
    for seq_id, locations in gene_locations.items():
        for location in locations:
            if location.id in gene_ids:
                filtered_gene_locations[seq_id].append(location)
    return filtered_gene_locations


def provide_gene_locations_to_loaders(
    viewer: GeneViewer, ids_to_visualize: set, locations_to_process
):
    """Provides gene locations to loaders that require them."""
    for loader in viewer.regions_loaders:
        loader.limit_to_genes(ids_to_visualize)

    for loader in viewer.sequences_loaders:
        loader.set_gene_locations(locations_to_process)

    for track_loaders in viewer.track_loaders.values():
        for loader in track_loaders:
            loader.set_gene_locations(locations_to_process)


def create_viewer_dir(dir: Path, viewer_id: str):
    """Creates a directory for the viewer and returns its path."""
    viewer_dir = dir / "visualizations" / f"{viewer_id}"
    if viewer_dir.exists():
        for file in viewer_dir.iterdir():
            if file.is_file():
                file.unlink()
    else:
        viewer_dir.mkdir(parents=True, exist_ok=True)
    return viewer_dir
