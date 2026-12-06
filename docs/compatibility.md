---
description: Which Linked.Archi packages each release uses.
---

# Compatibility

Each row is a release and the Linked.Archi packages it uses, read from its manifests at its release tag, or from
npm. A version that is not the latest has the latest beside it.

- la-gram's canvas and editing session are released with la-gram, under its version, and name the kernel as their
  peer: install the kernel version they name.
- The view renderers name the exact `view-contracts` version they were built with.

--8<-- "compatibility-list.md"
