import getpass
from dataclasses import asdict
from pathlib import Path

from .application import load
from .contracts import (
    ConnectorRegistry,
    PolicyHooks,
    ReviewRecord,
    SQLiteConnector,
)
from .entity import (
    Content,
    Entity,
    KnowledgeObject,
    ObjectRef,
    Relation,
)
from .operations.extensions import ExtensionsOperations
from .operations.inspection import InspectionOperations
from .operations.knowledge import KnowledgeOperations
from .operations.ontology import OntologyOperations
from .operations.relations import RelationsOperations
from .operations.retrieval import RetrievalOperations
from .projections import navigation
from .projections.semantic import SQLiteVectorIndex
from .records import require
from .runtime.dispatch import OPERATION_THEMES as _OPERATION_THEMES
from .runtime.dispatch import Transaction as _Transaction
from .runtime.dispatch import (
    dispatch,
    operation,
)
from .store import Store

OPERATION_THEMES = _OPERATION_THEMES
Transaction = _Transaction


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
        connector_registry=None,
        policy_hooks=None,
        embedding_provider=None,
    ):
        self.root = Path(root).resolve()
        self.safe = safe
        self._app = None
        self.actor = actor or getpass.getuser()
        self.connector_registry = connector_registry or ConnectorRegistry()
        Store(self.root, self.actor).initialize()
        if self.connector_registry.get("sqlite") is None:
            self.connector_registry.register(
                SQLiteConnector(self.root / ".factbase" / "facts.sqlite")
            )
        self.policy_hooks = policy_hooks or PolicyHooks()
        self.embedding_provider = embedding_provider
        self._python_current_cache = {}
        self.semantic_index = SQLiteVectorIndex(
            self.root / ".factbase" / "semantic.sqlite"
        )
        Store._semantic_bindings = getattr(Store, "_semantic_bindings", {})
        Store._semantic_bindings[str(self.root)] = (
            self.embedding_provider,
            self.semantic_index,
        )
        # Operation Store instances are created per call; retain optional
        # retrieval adapters on the facade for dispatch to bind.

    @property
    def application(self):
        self._app = load(self.root, self.safe, self._app)
        return self._app

    def _operations(self, app):
        operations = {}
        for cls in type(self).__mro__:
            for value in vars(cls).values():
                if hasattr(value, "operation"):
                    operations[value.operation.name] = value.operation
        for name, item in app.entries["command"].items():
            require(name not in operations, "reserved core command: " + name)
            wrapper = operation("write" if item.write else "read", command=name)(
                item.fn
            )
            operations[name] = wrapper.operation
        return operations

    def call(self, command, **options):
        operations = self._operations(self.application)
        require(
            command in operations and operations[command].public,
            "unknown command: " + command,
        )
        spec = operations[command]
        if spec.mode == "local":
            store = Store(self.root, self.actor)
            store.safe = self.safe
            store.app = self.application
            store.connector_registry = self.connector_registry
            store.policy_hooks = self.policy_hooks
            store.operations = operations
            return spec.handler(store, **options)
        store = Store(self.root, self.actor)
        store.safe = self.safe
        store.app = self.application
        store.connector_registry = self.connector_registry
        store.policy_hooks = self.policy_hooks
        store.embedding_provider = self.embedding_provider
        store.semantic_index = self.semantic_index
        store.operations = operations
        store.handlers = {k: v.fn for k, v in store.app.entries["content"].items()}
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

    def save(self, entity: KnowledgeObject):
        """Persist a native entity using optimistic revision checks."""
        evidence = [
            asdict(ref if isinstance(ref, ObjectRef) else ObjectRef(ref))
            for ref in entity.evidence
        ]
        if isinstance(entity, Relation):
            return self.relate(
                entity.id,
                entity.type,
                entity.source.id,
                entity.target.id,
                name=entity.name,
                content=asdict(entity.content),
                source_rev=entity.source.rev,
                target_rev=entity.target.rev,
                expected=entity.rev,
                evidence=evidence,
                valid_from=entity.valid_from,
                valid_to=entity.valid_to,
                category=entity.category,
                confidence=entity.confidence,
            )

        require(isinstance(entity, Entity), "expected entity or relation")
        return self.put(
            entity.name,
            entity.type,
            asdict(entity.content),
            id=entity.id,
            expected=entity.rev,
            relations=entity.relations,
            evidence=evidence,
            confidence=entity.confidence,
        )

    def get(self, id, **options):
        return self.read(id, raw=True, **options)
