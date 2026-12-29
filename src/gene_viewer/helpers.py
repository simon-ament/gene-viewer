import hashlib
import json
from collections import defaultdict

from gene_viewer.types import GeneLocation


def _to_json(data) -> bytes:
    """Serializes `data` as compact, UTF-8 encoded JSON."""
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()


def _region_types_key(region_types: list[str] | None) -> str:
    """Concatenates the region types, returns "all" if the list in None."""
    return "_".join(region_types) if region_types is not None else "all"


def _hash_file(file_path: str, chunk_size: int = 8192) -> str:
    """Generates the SHA256 hash of a file."""

    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha256.update(chunk)
    return sha256.hexdigest()


def _binary_search_gene_locations(gene_locations, start, end):
    """Binary search to find the first gene location that overlaps with the given start and end."""
    low = 0
    high = len(gene_locations) - 1
    while low <= high:
        mid = (low + high) // 2
        gene_location = gene_locations[mid]
        if gene_location.end < start:
            low = mid + 1
        elif gene_location.start > end:
            high = mid - 1
        else:
            # Found an overlapping gene location, now find the first one
            while mid > 0 and gene_locations[mid - 1].end >= start:
                mid -= 1
            return mid
    return None


def _normalize_strand(strand: str | None, default: str | None = None) -> str | None:
    """Returns "+" or "-", or `default` if the strand is unknown (e.g. None or ".")."""
    return strand if strand in ("+", "-") else default


def _extend_inferred_bounds(
    bounds: list | None, start: int, end: int, strand: str | None
) -> list:
    """Extends a gene's inferred [start, end, strand] by a feature, creates them if missing.

    A mutable list is updated in place, as genes are inferred from many features.
    """
    known_strand = _normalize_strand(strand)  # unknown e.g. for introns
    if bounds is None:
        return [start, end, known_strand]
    if start < bounds[0]:
        bounds[0] = start
    if end > bounds[1]:
        bounds[1] = end
    if known_strand is not None:
        bounds[2] = known_strand
    return bounds


def _merge_gene_locations(explicit_gene_locations, inferred_bounds):
    """Merges per-sequence gene locations, sorted by start.

    `explicit_gene_locations` maps seq ID -> gene ID -> GeneLocation, `inferred_bounds`
    seq ID -> gene ID -> [start, end, strand]; explicit locations win.
    """
    merged = {}
    for seq_id in explicit_gene_locations.keys() | inferred_bounds.keys():
        locations = dict(explicit_gene_locations.get(seq_id, {}))
        for gene_id, (start, end, strand) in inferred_bounds.get(seq_id, {}).items():
            if gene_id not in locations:
                locations[gene_id] = GeneLocation(gene_id, seq_id, start, end, strand or "+")
        merged[seq_id] = sorted(locations.values(), key=lambda g: g.start)
    return merged


def _lines_with_offsets(file):
    """Yields (byte offset, undecoded line) for every line of a binary file."""
    offset = 0
    for line in file:
        yield offset, line
        offset += len(line)


def _read_line_at(file, offset):
    """Reads a line from a binary file at a given byte offset."""
    file.seek(offset)
    raw_line = file.readline()
    return raw_line.decode("utf-8")


def _read_line(file):
    """Reads a line from a binary file at the current position."""
    raw_line = file.readline()
    return raw_line.decode("utf-8")

def _is_wanted(gene_id, gene_list):
    """Checks if a gene ID is in the provided gene list or if no list is provided."""
    return gene_list is None or gene_id in gene_list

