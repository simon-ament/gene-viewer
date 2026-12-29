from abc import ABC, abstractmethod

from gene_viewer.types import GeneLocation


class Loader(ABC):
    def __init__(self):
        self._lazy_init_done = False
        self._indexes = {}

    @abstractmethod
    def cache_id(self):
        pass

    def _lazy_init(self):
        """Perform any deferred initialization here. Cache_id should be available before this is called."""

    @abstractmethod
    def load_gene(self, gene: GeneLocation):
        if not self._lazy_init_done:
            self._lazy_init()
            self._lazy_init_done = True

    def use_indexes(self, indexes: dict):
        """Use the provided indexes for loading data."""
        self._indexes = indexes

    def _get_index(self, index_key: str, create: callable):
        """Return existing index or create a new one if it doesn't exist."""
        if index_key not in self._indexes:
            self._indexes[index_key] = create()
        return self._indexes[index_key]
