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


def _merge_gene_locations(explicit_gene_locations, inferred_gene_locations):
    """Combine explicit and inferred gene locations into a single dictionary."""
    combined_gene_locations = defaultdict(list)

    # add explicit gene locations
    for gene_id, gene_location in explicit_gene_locations.items():
        combined_gene_locations[gene_location.seq_id].append(gene_location)

    # add inferred gene locations, avoiding duplicates
    for gene_id, gene_location in inferred_gene_locations.items():
        if gene_id not in explicit_gene_locations:
            seq_id = gene_location["seq_id"]
            inferred = GeneLocation(
                id=gene_id,
                seq_id=seq_id,
                start=gene_location["start"],
                end=gene_location["end"],
                strand=gene_location["strand"],
            )
            combined_gene_locations[seq_id].append(inferred)

    # sort the gene locations by start position for each sequence ID
    for seq_id in combined_gene_locations:
        combined_gene_locations[seq_id] = sorted(
            combined_gene_locations[seq_id], key=lambda g: g.start
        )

    return combined_gene_locations
