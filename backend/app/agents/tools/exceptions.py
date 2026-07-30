class LiteratureSearchError(Exception):
    """Base class for literature-source tool failures."""


class ArxivSearchError(LiteratureSearchError):
    pass


class SemanticScholarError(LiteratureSearchError):
    pass


class CrossrefError(LiteratureSearchError):
    pass
