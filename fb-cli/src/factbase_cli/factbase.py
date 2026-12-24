import getpass
from dataclasses import asdict
from functools import cached_property
from pathlib import Path

from .application import OperationSpec, load
from .contracts import PolicyHooks, ReviewRecord
from .entity import (
    Content,
    Entity,
    ObjectRef,
)
from .operations.extensions import ExtensionsOperations
from .operations.inspection import InspectionOperations
from .operations.knowledge import KnowledgeOperations
from .operations.ontology import OntologyOperations
from .operations.relations import RelationsOperations
from .operations.retrieval import RetrievalOperations
from .projections import navigation
from .projections.semantic import EmbeddingProvider
from .records import require
from .runtime.dispatch import OPERATION_THEMES as OPERATION_THEMES
from .runtime.dispatch import Transaction as Transaction
from .runtime.dispatch import dispatch
from .store import Store


class Factbase(
    KnowledgeOperations,
    InspectionOperations,
    RelationsOperations,
    RetrievalOperations,
    OntologyOperations,
    ExtensionsOperations,
):
    def __init__(
        self,
        root=".",
        actor=None,
        *,
        safe=False,
        policy_hooks=None,
        embedding_provider: EmbeddingProvider | None = None,
    ):
        self.root = Path(root).resolve()
        self.safe = safe
        self.actor = actor or getpass.getuser()
        Store(self.root, self.actor).initialize()
        self.policy_hooks = policy_hooks or PolicyHooks()
        self.embedding_provider = embedding_provider

    @cached_property
    def application(self):
        return load(self.root, self.safe)

    def _operations(self, app):
        operations = {}
        for cls in type(self).__mro__:
            for value in vars(cls).values():
                if hasattr(value, "operation"):
                    operations[value.operation.name] = value.operation
        for name, item in app.entries["command"].items():
            require(name not in operations, "reserved core command: " + name)
            operations[name] = OperationSpec.from_handler(name, item.fn, write=item.write, extension=True)
        return operations

    def _store(self):
        store = Store(self.root, self.actor)
        store.safe = self.safe
        store.app = self.application
        store.policy_hooks = self.policy_hooks
        store.embedding_provider = self.embedding_provider
        store.operations = self._operations(store.app)
        store.handlers = {k: v.fn for k, v in store.app.entries["content"].items()}
        return store

    def call(self, command, **options):
        store = self._store()
        spec = store.operations.get(command)
        require(spec and spec.public, "unknown command: " + command)
        if spec.mode == "local":
            return spec.handler(store, **options)
        return dispatch(store, spec, options)

    def encode(self, name, value):
        """Convert a native project value to a portable content envelope."""
        codec = self.application.resolve("codec", name)
        require(codec, "unknown codec: " + name)
        return Content(codec.fn.encode(value), value_type=name)

    def decode(self, content):
        codec = self.application.resolve("codec", content.value_type)
        return codec.fn.decode(content.value) if codec else content.native

    def review_record(self, record: ReviewRecord):
        """Persist a review as a regular revision, bound to target and revision."""
        target, revision = navigation.resolve(self, record.target, record.revision)
        self.get(target, rev=revision)
        return self.put(
            record.kind,
            "Review",
            {
                "kind": "review",
                **record.to_dict(),
                "target": target,
                "revision": revision,
            },
            id=record.id,
            expected=0,
        )

    def save(self, entity: Entity):
        """Persist a native entity using optimistic revision checks."""
        evidence = [
            asdict(ref if isinstance(ref, ObjectRef) else ObjectRef(ref))
            for ref in entity.evidence
        ]
        return self.put(
            entity.name,
            entity.type,
            asdict(entity.content),
            id=entity.id,
            expected=entity.rev,
            evidence=evidence,
            confidence=entity.confidence,
        )

    def get(self, id, **options):
        return self.read(id, raw=True, **options)
