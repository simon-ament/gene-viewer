---
title: Processor
description: Write your own processing step for gene data.
sidebar:
  order: 7
---

A processor changes the loaded data of each gene before it is visualized, e.g. to merge, filter, or add regions. The built-in processors are listed under [Processing data](/python/gene-viewer#processing-data). For anything else, write a subclass of `Processor` and add it with `add_processor`.

## Structure

A processor defines four things:

- `id`: A unique name. Change it (e.g. `"my_processor_v2"`) whenever the processor's output changes, so that old [cache](/python/gene-viewer#savedir) entries are not reused.
- `input`: A tuple of the data types it reads: `"regions"`, `"sequences"`, `"probes"`, and/or `"tracks"`.
- `output`: A tuple of the data types it changes.
- `process(data)`: Receives a `dict` with one entry per `input` type (formats as described under [JSON Format](/json/gene)) and returns a `dict` containing at least every `output` type.

Processors run in the order they were added. Each one sees the output of the previous ones.

## Example

Remove all regions shorter than 10 bases:

```py
from gene_viewer.processor import Processor


class RemoveShortRegions(Processor):
    id = "remove_short_regions_v1"
    input = ("regions",)
    output = ("regions",)

    def process(self, data):
        for transcript_id, regions in data["regions"].items():
            data["regions"][transcript_id] = [
                region
                for region in regions
                if region["end"] - region["start"] + 1 >= 10
            ]
        return data


viewer.add_processor(RemoveShortRegions())
```
