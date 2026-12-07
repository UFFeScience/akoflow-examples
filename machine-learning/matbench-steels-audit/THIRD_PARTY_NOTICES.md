# Third-party notices

- Matbench source code is MIT-licensed by the Hacking Materials Research Group.
- `matbench_steels` is attributed by the Matbench and Automatminer dataset
  documentation to Citrine Informatics, dataset `steel_strength` (312
  experimental yield-strength records, MPa). Its raw records are fetched at
  runtime, used only to score the pinned predictions, and are not redistributed
  in this repository, the build image, Hub files, or result artifacts.
- The archived Automatminer Express v2020 predictions and Matbench split
  manifest are fetched from the pinned Matbench commit. Only aggregate fold
  metrics and counts are retained as execution outputs.

Sources: <https://github.com/materialsproject/matbench/tree/fab9b918191fc7b904f6b79042fd378387e3ba48>
and <https://hackingmaterials.lbl.gov/automatminer/datasets.html>.
