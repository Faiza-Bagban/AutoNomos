class LiteratureSearchError(Exception):
    """Base class for literature-source tool failures."""


class ArxivSearchError(LiteratureSearchError):
    pass


class SemanticScholarError(LiteratureSearchError):
    pass


class CrossrefError(LiteratureSearchError):
    pass


class OpenAlexError(LiteratureSearchError):
    pass


class IeeeXploreError(LiteratureSearchError):
    pass


class UnpaywallError(Exception):
    """Raised by per-paper full-text enrichment failures. Not a LiteratureSearchError
    since Unpaywall isn't a search source - it's an enrichment pass over papers a
    search source already found.
    """
