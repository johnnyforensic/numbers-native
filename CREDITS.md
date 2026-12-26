# Provenance and scope

## Local work

The project adapts the archive, wire, formatting, snapshot, PDFKit and test patterns developed in the local Keynote Format Lab and Pages Format Lab. It has independent code, distinct controls and no runtime imports from either project. The Numbers-specific workbook model, reference handling, series dependencies, guarded mutations and app checks live here. Behavior was measured with synthetic native files. The project is independent of Apple.

## Open-source reference material

- [numbers-parser](https://github.com/masaccio/numbers-parser) 4.23.2, copyright 2021 Jon Connell, MIT. The native function ID table in `numbers_lab/functionmap.py` derives from that project. The full [copyright and permission notice](licenses/numbers-parser.rst) accompanies the source. The appended upstream acknowledgments link to the corresponding upstream files. PHI was independently established as 385 in a Numbers-authored specimen. Some upstream IDs correspond to names outside the current Apple help index. An ID alone does not enable writing.
- The [4.23.2 release](https://pypi.org/project/numbers-parser/4.23.2/) wheel SHA-256 was `4ef3729e636ec8377015dd525236d6acfa2f1957cc794c36e17498840ccd9e32`. Its bundled descriptors were consulted as static reference data. Its blank fixture and nine [public test cases](https://github.com/masaccio/numbers-parser/tree/64cf925701c34a6a5357c4d510988191d5a270d3/tests/data) were used for local read-only checks. The wheel, descriptors and all fixture documents are excluded from the source package.
- [numbers-parser limitations](https://masaccio.github.io/numbers-parser/limitations.html) informed the decision to develop a separate native formula writer. [SheetJS file formats](https://docs.sheetjs.com/docs/miscellany/formats/) and [LibreOffice libetonyek](https://github.com/LibreOffice/libetonyek) were surveyed for interoperability. No code or assets from the latter two projects are included. No conversion engine is a runtime dependency.
- The canvas PNG is an original, generated geometric test pattern. The README image shows one page of a synthetic example rendered from its Numbers PDF export. The JSON plans, case predictions, explanatory text, coverage labels and helper scripts are local project material. Python standard-library and macOS system frameworks are used at runtime. Development-only analysis tools are excluded.

## Apple material

The guide indexes contain identifiers, function names, topic labels and links to [Numbers for Mac](https://support.apple.com/guide/numbers/welcome/mac) and [Formulas and Functions Help](https://support.apple.com/guide/functions/welcome/web). The CLI reads localized syntax from the user's installed FunctionHelp bundle on demand. No help articles, app bundle resources, Apple templates, style donor files or workbook thumbnails are embedded in the portable source.

A separate read-only compatibility survey checked ordinary installed Traditional templates with chooser metadata and no `_PM` marker. The survey kept identifiers, hashes and counts locally. No template document or content was added to the distribution.

Local controls were created through Numbers using Blank, simple synthetic data and default chart palettes. They stay separate and private. The demos, native captures and PDF are also excluded from the portable package. The references above retain their original licenses. No license to redistribute Apple components is implied. See the [project notice](NOTICE.md) and the [Mozilla Public License 2.0](LICENSE) for the terms applicable to the original source.
