from Bio import SeqIO
from collections import defaultdict
from typing import Any

# TODO: write parsers as generators


def _parse_GTF_line(line: str) -> dict:
    """Parses a single line of a GTF file and returns a dictionary of its fields."""
    fields = line.strip().split("\t")
    if len(fields) != 9:
        print(f"Parsing GTF line: {line.strip()}")
        raise ValueError("Invalid GTF line: must have 9 fields.")

    return {
        "seqname": fields[0],
        "source": fields[1],
        "feature": fields[2],
        "start": int(fields[3]),
        "end": int(fields[4]),
        "score": fields[5] if fields[5] != "." else None,
        "strand": fields[6] if fields[6] != "." else None,
        "frame": fields[7] if fields[7] != "." else None,
        "attributes": fields[8] if fields[8] != "." else None,
    }


def _get_GTF_attribute(attributes: str, key: str):
    # fast search for the key in the attributes string (not using regex for performance reasons)
    key_pattern = f'{key} "'
    start_index = attributes.find(key_pattern)
    if start_index == -1:
        return None
    # Find the end of the value (the closing quote)
    end_index = attributes.find('"', start_index + len(key_pattern))
    if end_index == -1:
        return None
    return attributes[start_index + len(key_pattern) : end_index]


def _parse_GFF3_line(line: str) -> dict:
    """Parses a single line of a GFF3 file and returns a dictionary of its fields."""
    fields = line.strip().split("\t")
    if len(fields) != 9:
        print(f"Parsing GFF3 line: {line.strip()}")
        raise ValueError("Invalid GFF3 line: must have 9 fields.")

    return {
        "seqid": fields[0],
        "source": fields[1],
        "type": fields[2],
        "start": int(fields[3]),
        "end": int(fields[4]),
        "score": fields[5] if fields[5] != "." else None,
        "strand": fields[6] if fields[6] != "." else None,
        "phase": fields[7] if fields[7] != "." else None,
        "attributes": fields[8] if fields[8] != "." else None,
    }


def _get_GFF3_attribute(attributes: str | None, key: str) -> str | None:
    """Returns the value of `key` in a GFF3 attribute column, or None if it is absent."""
    # fast search for the key in the attributes string (not using regex for performance reasons)
    if not attributes:
        return None
    key_pattern = f"{key}="
    # only match whole keys, so "ID" does not match inside "gene_ID"
    if attributes.startswith(key_pattern):
        value_start = len(key_pattern)
    else:
        key_start = attributes.find(f";{key_pattern}")
        if key_start == -1:
            return None
        value_start = key_start + 1 + len(key_pattern)
    # the value ends at the next semicolon or at the end of the string
    value_end = attributes.find(";", value_start)
    if value_end == -1:
        return attributes[value_start:]
    return attributes[value_start:value_end]


def _split_feature_line(line: bytes, format_name: str) -> list[bytes]:
    """Splits an undecoded GTF or GFF3 line into its 9 tab-separated fields."""
    fields = line.strip().split(b"\t")
    if len(fields) != 9:
        raise ValueError(
            f"Invalid {format_name} line: must have 9 fields: {line.strip()!r}"
        )
    return fields


def _decode_optional(field: bytes) -> str | None:
    """Decodes a GTF or GFF3 column, where "." means the value is missing."""
    return None if field == b"." else field.decode()


def _get_GTF_attribute_bytes(attributes: bytes, key: bytes) -> bytes | None:
    """Like `_get_GTF_attribute`, for an undecoded attribute column."""
    key_pattern = key + b' "'
    start_index = attributes.find(key_pattern)
    if start_index == -1:
        return None
    value_start = start_index + len(key_pattern)
    value_end = attributes.find(b'"', value_start)
    if value_end == -1:
        return None
    return attributes[value_start:value_end]


def _get_GFF3_attribute_bytes(attributes: bytes, key: bytes) -> bytes | None:
    """Like `_get_GFF3_attribute`, for an undecoded attribute column."""
    key_pattern = key + b"="
    # only match whole keys, so "ID" does not match inside "gene_ID"
    if attributes.startswith(key_pattern):
        value_start = len(key_pattern)
    else:
        key_start = attributes.find(b";" + key_pattern)
        if key_start == -1:
            return None
        value_start = key_start + 1 + len(key_pattern)
    # the value ends at the next semicolon or at the end of the string
    value_end = attributes.find(b";", value_start)
    if value_end == -1:
        return attributes[value_start:]
    return attributes[value_start:value_end]


def _parse_BED_line(line: str) -> dict:
    """Parses a single line of a BED file and returns a dictionary of its fields."""
    fields = line.strip().split("\t")
    if len(fields) < 3:
        print(f"Parsing BED line: {line.strip()}")
        raise ValueError("Invalid BED line: must have at least 3 fields.")

    return {
        "chrom": fields[0],
        "chromStart": int(fields[1]),
        "chromEnd": int(fields[2]),
        "name": fields[3] if len(fields) > 3 else None,
        "score": float(fields[4]) if len(fields) > 4 else None,
        "strand": fields[5] if len(fields) > 5 else None,
        "thickStart": int(fields[6]) if len(fields) > 6 else None,
        "thickEnd": int(fields[7]) if len(fields) > 7 else None,
        "itemRgb": fields[8] if len(fields) > 8 else None,
        "blockCount": int(fields[9]) if len(fields) > 9 else None,
        "blockSizes": fields[10] if len(fields) > 10 else None,
        "blockStarts": fields[11] if len(fields) > 11 else None,
    }


SEPARATOR_FASTA_HEADER_FIELDS = "::"
SEPARATOR_FASTA_HEADER_FIELDS_LIST = ";"


def _parse_ODT_fasta_header(
    header,
) -> tuple[str, dict[str, list[Any]], dict[str, list[Any]]]:
    """Parses the header of a FASTA sequence to extract region, coordinates, and additional information."""

    assert header is not None, "empty faster header"
    additional_info: dict[str, list[str | int]]
    coordinates = defaultdict(list)

    header_entries = header.split(SEPARATOR_FASTA_HEADER_FIELDS)
    assert len(header_entries) == 3
    region, info, raw_coordinates = header_entries

    # the additional info field should be parsed, save information in dict
    info_list = info.split(SEPARATOR_FASTA_HEADER_FIELDS_LIST)
    additional_info = defaultdict(list)
    for infos in info_list:
        key, value = infos.split("=", maxsplit=1)
        additional_info[key].append(value)

    header_coordinates = raw_coordinates.split(SEPARATOR_FASTA_HEADER_FIELDS_LIST)
    for header_coordinate in header_coordinates:
        chromosome, start, end, strand = _parse_ODT_fasta_coordinate(header_coordinate)
        coordinates["chromosome"].append(chromosome)
        coordinates["start"].append(start)
        coordinates["end"].append(end)
        coordinates["strand"].append(strand)

    return region, dict(additional_info), dict(coordinates)


def _parse_ODT_fasta_coordinate(entry: str) -> tuple[str, int, int, str]:
    """return (chromosome, start, end, strand)"""
    chromosome, rest = entry.split(":", maxsplit=1)
    start, rest = rest.split("-", maxsplit=1)
    end, rest = rest.split("(", maxsplit=1)
    strand = rest[0]
    return chromosome, int(start), int(end), strand


def _parse_genbank_features(file_path: str):
    """Return a generator that yields features, sequences, and sequence IDs (genes only) from a GenBank file."""
    with open(file_path, "r") as handle:
        for record in SeqIO.parse(handle, "genbank"):
            for feature in record.features:
                if feature.type == "gene":
                    yield feature, str(feature.extract(record.seq)), record.id
                else:
                    yield feature, None, record.id
