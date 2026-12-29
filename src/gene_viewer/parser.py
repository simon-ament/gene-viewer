import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from Bio.SeqFeature import Location, SeqFeature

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
        "score": float(fields[4]) if len(fields) > 4 and fields[4] != "." else None,
        "strand": fields[5] if len(fields) > 5 and fields[5] != "." else None,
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


# GenBank feature tables use fixed columns: keys start in column 6, values in column 22
_GENBANK_KEY_COLUMN = 5
_GENBANK_VALUE_COLUMN = 21
_GENBANK_CONTINUATION = b" " * _GENBANK_VALUE_COLUMN
# characters of a GenBank sequence line that are not bases
_GENBANK_NON_BASES = b"0123456789 \t\r\n"


class GenbankSequenceLayout(NamedTuple):
    """Where a GenBank record's sequence lies in the file, so bases can be read by position."""

    offset: int  # byte offset of the first sequence line
    line_bases: int  # bases per full sequence line
    line_bytes: int  # bytes per full sequence line, including position numbers and spaces


@dataclass
class GenbankFeatureScan:
    """A feature as found by the scanner, with only what is needed to index it."""

    offset: int  # byte offset of the feature's first line, to parse it later
    type: str
    location: str  # e.g. "complement(join(100..200,300..400))"
    gene: str | None = None  # the /gene qualifier


@dataclass
class GenbankRecordScan:
    """A record as found by the scanner."""

    id: str
    length: int
    features: list[GenbankFeatureScan] = field(default_factory=list)
    sequence_layout: GenbankSequenceLayout | None = None  # None if it has no sequence


def _scan_genbank_records(data):
    """Yields every record of a GenBank file, given as bytes-like `data` with readline().

    Only the structure is scanned: feature details are parsed on demand by
    `_parse_genbank_feature`, and sequence lines are skipped.
    """
    data.seek(0)
    while line := data.readline():
        if line.startswith(b"LOCUS"):
            yield _scan_genbank_record(data, line)


def _scan_genbank_record(data, locus_line: bytes) -> GenbankRecordScan:
    """Scans one record, from after its LOCUS line to its closing // line."""
    length = re.search(rb"(\d+) (?:bp|aa)", locus_line)
    record = GenbankRecordScan(
        id=locus_line.split()[1].decode(), length=int(length[1]) if length else 0
    )
    while (line := data.readline()) and not line.startswith(b"//"):
        if line.startswith(b"VERSION") and len(line.split()) > 1:
            record.id = line.split()[1].decode()  # accession.version, like Biopython
        elif line.startswith(b"FEATURES"):
            record.features = _scan_genbank_features(data)
        elif line.startswith(b"ORIGIN"):
            record.sequence_layout = _genbank_sequence_layout(data, data.tell(), record.length)
            # skip the sequence lines, up to the record's // line (or the end of the file)
            record_end = data.find(b"\n//", data.tell() - 1)
            data.seek(record_end + 1 if record_end != -1 else len(data))
    return record


def _scan_genbank_features(data) -> list[GenbankFeatureScan]:
    """Scans a FEATURES section, leaving `data` at the line after it."""
    features = []
    in_location = False  # a location may continue over several lines
    while True:
        offset = data.tell()
        line = data.readline()
        if not line.startswith(b" "):  # the next section, e.g. ORIGIN, or the end of the file
            data.seek(offset)
            return features

        value = line[_GENBANK_VALUE_COLUMN:].strip()
        if not line.startswith(_GENBANK_CONTINUATION):  # a key in column 6 starts a feature
            key = line[_GENBANK_KEY_COLUMN:_GENBANK_VALUE_COLUMN].strip().decode()
            features.append(GenbankFeatureScan(offset, key, value.decode()))
            in_location = True
        elif value.startswith(b"/"):
            in_location = False
            if value.startswith(b'/gene="'):
                features[-1].gene = value[len(b'/gene="') :].rstrip(b'"').decode()
        elif in_location:
            features[-1].location += value.decode()


def _genbank_sequence_layout(data, offset: int, length: int):
    """Returns the layout of the sequence starting at `offset`, or None if it is empty."""
    first_line = data[offset : data.find(b"\n", offset) + 1]
    if length == 0 or not first_line or first_line.startswith(b"//"):
        return None
    layout = GenbankSequenceLayout(
        offset,
        line_bases=len(first_line.translate(None, _GENBANK_NON_BASES)),
        line_bytes=len(first_line),
    )

    # positions are computed from equally long lines, so check the last line starts as expected
    last_line_index = (length - 1) // layout.line_bases
    last_line_start = offset + last_line_index * layout.line_bytes
    last_line_number = data[last_line_start : last_line_start + layout.line_bytes].split()[:1]
    if last_line_number != [str(last_line_index * layout.line_bases + 1).encode()]:
        raise ValueError(
            f"Unsupported GenBank sequence layout: sequence lines at byte {offset} differ in length."
        )
    return layout


def _read_genbank_sequence(data, layout: GenbankSequenceLayout, start: int, end: int) -> str:
    """Returns the forward-strand bases [start, end) (0-based) of a record's sequence."""
    first_line = start // layout.line_bases
    last_line = (end - 1) // layout.line_bases
    lines = data[
        layout.offset + first_line * layout.line_bytes : layout.offset
        + (last_line + 1) * layout.line_bytes
    ]
    # a short last line lets the slice reach past the sequence, those bytes are cut off below
    bases = lines.translate(None, _GENBANK_NON_BASES)
    skip = start - first_line * layout.line_bases
    return bases[skip : skip + end - start].decode().upper()


def _parse_genbank_feature(data, offset: int) -> SeqFeature:
    """Parses the feature starting at byte `offset` of a GenBank file."""
    data.seek(offset)
    first_line = data.readline().decode()
    type = first_line[_GENBANK_KEY_COLUMN:_GENBANK_VALUE_COLUMN].strip()
    lines = [first_line[_GENBANK_VALUE_COLUMN:].strip()]
    while (line := data.readline()).startswith(_GENBANK_CONTINUATION):
        lines.append(line.decode()[_GENBANK_VALUE_COLUMN:].strip())

    # the location ends where the first qualifier starts
    qualifiers_start = next(
        (i for i, line in enumerate(lines) if line.startswith("/")), len(lines)
    )
    return SeqFeature(
        location=Location.fromstring("".join(lines[:qualifiers_start])),
        type=type,
        qualifiers=_parse_genbank_qualifiers(lines[qualifiers_start:]),
    )


def _parse_genbank_qualifiers(lines: list[str]) -> dict[str, list[str]]:
    """Parses qualifier lines into {key: [values]}, joining values that span several lines."""
    texts = []  # one text per qualifier
    for line in lines:
        is_inside_quotes = bool(texts) and texts[-1].count('"') % 2 == 1
        if line.startswith("/") and not is_inside_quotes:
            texts.append(line)
        else:  # protein sequences are wrapped without spaces, free text with spaces
            separator = "" if texts[-1].startswith("/translation=") else " "
            texts[-1] += separator + line

    qualifiers = defaultdict(list)
    for text in texts:
        key, _, value = text[1:].partition("=")
        if value.startswith('"'):
            value = value[1:-1].replace('""', '"')  # quotes inside values are doubled
        qualifiers[key].append(value)
    return dict(qualifiers)
