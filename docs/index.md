---
description: The Linked.Archi tools and packages, what each one is for, and how they fit together.
---

# Linked.Archi tools

Linked.Archi describes architecture in RDF, against the metamodels published at
[meta.linked.archi](https://meta.linked.archi/). The tools below model it, keep it in Git, bring it in from other
notations, publish it and query it. They share one model kernel, so a model one of them saves is read the same way
by the others.

--8<-- "tools-list.md"

## How they fit together

- **Designing a metamodel.** [Metamodel Studio](tools/metamodel-studio.md) designs a metamodel and generates the
  ontology, shapes, taxonomy, viewpoints and notation the other tools read.
- **Modelling.** [la-gram](tools/la-gram.md) draws and edits models against a metamodel, checking each change.
- **Models in Git.** [la-gram-git](tools/la-gram-git.md) checks, rewrites and merges model files in Git and in CI.
- **From other notations.** The [converters](tools/converters.md) bring ArchiMate, BPMN, PlantUML, Structurizr/C4,
  Backstage and LeanIX models into RDF.
- **Publishing.** [rdf2docs](tools/rdf2docs.md) turns a model into a documentation site, its views drawn by
  la-gram's canvas.
- **Querying.** The [agent skills](tools/agent-skills.md) let a coding agent query a model with tested SPARQL
  templates.
- **Working as a team.** The [workspace](tools/workspace.md) shows a model as an inventory, fact sheets, reports and
  diagrams, and the [platform](tools/platform.md) hosts models for review and publication.

## Packages

The libraries the tools share are on npm under `@linked.archi`. [Packages](packages.md) says what each one does and
which tools use it, and [Compatibility](compatibility.md) lists the versions each release uses.

## Elsewhere

- [meta.linked.archi](https://meta.linked.archi/): the metamodels, vocabularies and modelling guides.
- [pub.linked.archi](https://pub.linked.archi/): articles.
- [Sample models](https://github.com/linked-archi/sample-models): the models the demos document.
- [github.com/linked-archi](https://github.com/linked-archi): the source.
