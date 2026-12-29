---
hide:
  - toc
description: >-
  The Linked.Archi tools and packages: the approach behind them, what each tool is for, and how the tools and the
  packages they share fit together.
---

# Linked.Archi tools

Linked.Archi is an open-source project for architecture knowledge management. It describes architecture in RDF,
against metamodels published as linked data at [meta.linked.archi](https://meta.linked.archi/), so that models from
many tools combine into one knowledge graph that people, CI pipelines and AI agents can query. The tools on this site
model that architecture, keep it in Git, bring it in from other notations, publish it and query it.

!!! info "Who this site is for"
    People who install, run or build on the tools: the pages name the standards and the packages the tools rest on.
    If RDF and SHACL are new to you, start with the modeller: [open la-gram in your browser](https://app.linked.archi/la-gram/),
    which needs no installation, or read
    [What is Linked.Archi?](https://meta.linked.archi/docs/guide/what-is-linked-archi/).

## Concepts and approach

- **One knowledge graph.** Architecture knowledge sits in many places: capabilities in an ArchiMate model, services
  in a catalogue, processes in BPMN, decisions in a wiki. Expressed in RDF, each model becomes a named graph with its
  provenance, and the graphs combine into one dataset without losing where each statement came from.
- **Metamodels are data.** Each modelling language and framework is published as a set of semantic assets: an OWL
  ontology for its meaning, SHACL shapes for validation, a SKOS taxonomy for classification, viewpoints, a notation
  and a manifest that names them all. ArchiMate 3.2 and 4.0, BPMN, UML, C4, EDGY, Backstage, LeanIX, TOGAF and
  others build on one core ontology, so their elements meet in the same views, shapes and queries.
- **W3C standards, each with one job.** RDF is the data model, OWL gives meaning, SHACL validates, SKOS classifies
  and SPARQL asks. Every relationship is a direct predicate for traversal, and also a resource of its own when it
  carries properties or provenance, joined by RDF 1.2's `rdf:reifies`.
- **One model kernel.** la-gram, la-gram-git, the workspace, the platform and rdf2docs' renderer run the same kernel.
  It loads a metamodel from its manifest and edits models by its rules, so a model one tool saves, another reads the
  same way. Neither la-gram nor the workspace has a language's rules in its code: they come from the metamodel.
- **Models in Git, checks in CI.** A model is a set of RDF files in a repository. la-gram-git keeps them in one
  canonical form and merges them by element; SHACL shapes check them on every push, and rdf2docs publishes them.
- **Open source.** The semantic assets are published under CC BY 4.0. la-gram, the kernel, rdf2docs, la-generate,
  Metamodel Studio, the converters, the workspace, the platform and the agent skills are under the Apache
  License 2.0.

The [guide to Linked.Archi](https://meta.linked.archi/docs/guide/what-is-linked-archi/) on meta.linked.archi covers
the approach in depth.

## Tools

The tools are listed by what they are for, and each category says how its tools work together.

--8<-- "tools-list.md"

[Guides and articles](reading.md) lists what to read about them: guides on meta.linked.archi and articles on
pub.linked.archi, by the same categories.

## Architecture

The tools share their model logic and their user interface through packages on npm. The view below is an
ArchiMate 4.0 model of them: the tools above, the packages they use below.

[![An ArchiMate 4.0 view: rdf2docs, la-gram, the workspace, linked-archi-authoring, la-gram-git, the platform and Metamodel Studio above; the diagram viewport, la-gram's canvas and session, the kernel, the view renderers and the metamodel engine below; meta.linked.archi under the kernel. la-gram is composed of its canvas and session, Metamodel Studio of its engine; the kernel serves la-gram, la-gram-git, the workspace and the platform; la-gram-git serves linked-archi-authoring; the workspace uses the canvas, the session, the viewport, the kernel and the view renderers.](architecture/linked-archi-tools.svg)](architecture/linked-archi-tools.svg)

*Seven tools, and the packages that let each one reuse what another built.*

<small>[View source model](architecture/linked-archi-tools.ttl) · [Try it out ▶](https://meta.linked.archi/docs/demos/playground-ttl.html?ttl=https://tools.linked.archi/architecture/linked-archi-tools.ttl){:target="_blank"}</small>

- **The kernel** is the model logic: la-gram, la-gram-git, the workspace and the platform use it directly, and
  rdf2docs through its renderer. It loads the metamodels published at meta.linked.archi, and carries copies of them.
- **la-gram** is built from its canvas and its editing session, and publishes both. The workspace embeds them to draw
  and edit diagrams, and rdf2docs draws every view of a documentation site with the canvas.
- **The workspace** also uses the platform's view renderers for its reports and capability map, and rdf2docs'
  diagram viewport for panning and zooming, the same controls rdf2docs' own pages have.
- **The platform** reads, checks and merges models with the kernel, and serves the workspace to the people who sign
  in. The view renderers are published from its repository, and its prototype uses them too.
- **linked-archi-authoring**'s skills run la-gram-git to lay out each model file they write as la-gram saves it,
  and to check it.
- **Metamodel Studio** is built from its authoring engine, published for other applications to author metamodels
  with.

The converters, la-generate and the agent skills are in the model and in no view: they meet the other tools through
the RDF files they write and read. [Packages](packages.md) says what each package does and who uses it, and
[Compatibility](compatibility.md) lists the versions each release uses.

## Linked.Archi elsewhere

- [linked.archi](https://linked.archi/): the project.
- [meta.linked.archi](https://meta.linked.archi/): the metamodels, vocabularies and modelling guides.
- [pub.linked.archi](https://pub.linked.archi/): articles.
- [Sample models](https://github.com/linked-archi/sample-models): the models the demos document.
- [github.com/linked-archi](https://github.com/linked-archi): the source.
