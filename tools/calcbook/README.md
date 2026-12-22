# Design calculation book

Builds docs/design-calcs.html and docs/design-calcs.pdf: the board's
design calculations drawn as hand calcs on engineering paper.

- calcs.py   every number in the book. Pure Python, no packages.
             `python3 tools/calcbook/calcs.py` prints all values.
- build.py   sheet text, sketches and page styling. Imports calcs.py.
- fonts/     Playpen Sans and Architects Daughter (SIL Open Font
             License), embedded in the HTML so it is one file.

## Rebuild

    python3 tools/calcbook/build.py
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
      --headless --no-pdf-header-footer \
      --print-to-pdf=docs/design-calcs.pdf docs/design-calcs.html

Or open docs/design-calcs.html in a browser and print to PDF
(US Letter, no margins, background graphics on).

When a part value changes in tools/schgen/design.py, change the same
value in calcs.py and in the sheet text in build.py, then rebuild.
Each sheet must fit its page: content that runs past the grid is cut
off, so check the PDF after editing.
