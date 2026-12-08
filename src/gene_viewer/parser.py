from Bio import SeqIO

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


def _get_GFF3_attribute(attributes: str, key: str):
    # fast search for the key in the attributes string (not using regex for performance reasons)
    key_pattern = f"{key}="
    start_index = attributes.find(key_pattern)
    if start_index == -1:
        return None
    # Find the end of the value (the next semicolon or end of string)
    end_index = attributes.find(";", start_index + len(key_pattern))
    if end_index == -1:
        return attributes[start_index + len(key_pattern) :]
    return attributes[start_index + len(key_pattern) : end_index]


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
        "score": fields[4] if len(fields) > 4 else None,
        "strand": fields[5] if len(fields) > 5 else None,
        "thickStart": int(fields[6]) if len(fields) > 6 else None,
        "thickEnd": int(fields[7]) if len(fields) > 7 else None,
        "itemRgb": fields[8] if len(fields) > 8 else None,
        "blockCount": int(fields[9]) if len(fields) > 9 else None,
        "blockSizes": fields[10] if len(fields) > 10 else None,
        "blockStarts": fields[11] if len(fields) > 11 else None,
    }


def _parse_ODT_Fasta_header(header: str) -> dict:
    """Parses a single header line of an ODT FASTA file and returns a dictionary of its fields."""
    region: str = ""
    additional_info: dict[str, list[str]] | str = {}
    coordinates: dict[str, list] = {
        "chromosome": [],
        "start": [],
        "end": [],
        "strand": [],
    }

    for index, header_entry in enumerate(header.split("::")):
        header_entry = header_entry.strip()
        if index == 0:
            region = header_entry
        elif index == 1:
            additional_info = {
                key: value.split(",")
                for key, value in (item.split("=") for item in header_entry.split(";"))
            }
        else:
            header_coordinates = header_entry.split(";")
            for header_coordinate in header_coordinates:
                coordinates["chromosome"].append(header_coordinate.split(":")[0])
                coordinates["start"].append(
                    int(header_coordinate.split(":")[1].split("-")[0])
                )
                coordinates["end"].append(
                    int(header_coordinate.split(":")[1].split("-")[1].split("(")[0])
                )
                coordinates["strand"].append(
                    header_coordinate.split("(")[1].split(")")[0]
                )

    return region, additional_info, coordinates


def _parse_genbank_features(file_path: str):
    """Return a generator that yields features and sequences (genes only) from a GenBank file."""
    with open(file_path, "r") as handle:
        for record in SeqIO.parse(handle, "genbank"):
            for feature in record.features:
                if feature.type == "gene":
                    yield feature, str(feature.extract(record.seq))
                else:
                    yield feature, None
