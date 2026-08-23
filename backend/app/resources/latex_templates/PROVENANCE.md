# Bundled LaTeX template provenance

These template files are bundled so the exported `.zip` (Slice 4) is self-contained
and doesn't depend on the compiling environment already having them installed. All
were fetched live from CTAN (or extracted from an official CTAN-distributed source
bundle) while building this feature - not hand-written, not assumed.

## `ieee/IEEEtran.cls`

- Source: `https://mirrors.ctan.org/macros/latex/contrib/IEEEtran/IEEEtran.cls`
- Version: 2015/08/26 V1.8b
- License: LaTeX Project Public License (LPPL) 1.3 - explicit in-file notice:
  "may be freely used, distributed and modified." Retain contribution notices per
  the license; this file is used unmodified.
- Fetched and used as-is.

## `springer/llncs.cls` + `springer/splncs04.bst`

- **Substituted for the originally-planned "svjour3".** That package name doesn't
  actually exist on CTAN - CTAN's actual Springer journal package is named
  `springer` (containing the older, per-journal `svjour` v1.8 system from 2000), and
  its own CTAN metadata lists `<license type='noinfo' />` - genuinely undocumented
  licensing, not a case of "technically fine but under-labeled." Rather than bundle
  a file with unclear redistribution terms, or silently drop the Springer option,
  substituted Springer's own **official, actively-maintained** LNCS package instead:
  more clearly licensed, more topically relevant for a CS research tool than the old
  math/physics-oriented svjour journals list, and it's what Springer itself tells
  authors to use for LNCS/CCIS/LNBIP/LNICST/IFIP AICT proceedings.
- Source: `https://mirrors.ctan.org/macros/latex/contrib/llncs.zip`
- Version: 2025/02/25 v2.26
- License: CC BY 4.0 (or later) - explicit in the package's own `readme.txt`, matches
  CTAN's `<license type='cc-by-4' />` metadata.
- Fetched and used as-is.

## `elsevier/elsarticle.cls`

- Source: `https://mirrors.ctan.org/macros/latex/contrib/elsarticle.zip`
- Version: 3.5 (2026-01-09)
- License: LPPL 1.3 or later - explicit in `elsarticle.ins`'s preamble text, matches
  CTAN's `<license type='lppl1.3' />` metadata.
- **Extraction caveat**: this package distributes as `elsarticle.dtx` + `elsarticle.ins`
  (a "docstrip" bundle) rather than a ready `.cls` file - normally built by running
  `latex elsarticle.ins` through a real TeX installation. No TeX toolchain was
  available in this development environment, so the `.cls` content was extracted
  directly from the single, non-nested `%<*class> ... %</class>` guard block in the
  `.dtx` source (verified there's exactly one guard pair of that type, at lines
  89-1528, plus an unrelated `driver` guard for documentation generation that isn't
  needed). This should be equivalent to the officially-generated file, but **has not
  been compile-tested end-to-end** since doing so requires a real LaTeX engine. If
  you hit a problem specifically with the Elsevier template, this is the first place
  to look - re-running the official `latex elsarticle.ins` yourself (or downloading
  a texlive-shipped copy) would produce a verified-identical file.

## Generic fallback

No file needed - the generic template just uses LaTeX's built-in `article` class,
available in every LaTeX installation without any bundling.
