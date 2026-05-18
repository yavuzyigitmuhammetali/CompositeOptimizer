# External Audit Basis

This project's external laminate audit is intentionally solver-independent. It is used for:

- manual solution editing,
- detailed PDF/report generation,
- export-side diagnostics,
- side-by-side comparison of baseline vs edited stacks.

It is not a certification tool. It is a high-detail engineering audit layer that translates widely used composite laminate design/manufacturing rules into localized, user-facing diagnostics.

## Rule Families Covered

The current audit family is organized around these rule groups:

- symmetry,
- balance and membrane-shear coupling,
- orientation percentage / minimum-presence checks,
- external-ply / outer-surface placement,
- regular distribution,
- max grouping / contiguity,
- interlaminar disorientation,
- drop-off continuity / blending,
- max dropping,
- surface / covering-ply protection,
- panel-order and grid sanity validation,
- optional material-aware CLT/ABD coupling diagnostics.

## Literature And Reference Basis

### FAA CSET course

Reference:

- FAA Composite Structural Engineering Technology Safety Awareness Course  
  https://rosap.ntl.bts.gov/view/dot/62771/dot_62771_DS1.pdf

Why it matters here:

- It anchors the audit in certification-oriented composite structural substantiation rather than solver convenience.
- It reinforces that laminate decisions must be read through safety, manufacturability, structural substantiation, and damage-tolerance consequences.

### Wing-skin stacking-sequence optimisation paper

Reference:

- Ntourmas et al., *Stacking sequence optimisation of an aircraft wing skin*  
  https://pure-oai.bham.ac.uk/ws/portalfiles/portal/188654948/s00158_022_03483_8.pdf

Why it matters here:

- It explicitly groups common laminate design/manufacturing rules into symmetry, balance, percentage rules, grouping, contiguity, disorientation, blending/continuity, maximum dropping, and external covering-ply protection.
- It is the main basis for the editor-facing tradeoff language. In particular, the paper notes that grouping and disorientation can conflict in practice, so the editor delta view explains improvements in one rule family alongside degradations in another.
- It also motivates prioritizing blending fidelity across neighboring laminates when recovering discrete stacks for real structures.

Implementation note:

- The UI audit uses these rule families as independent score cards rather than collapsing them into a single opaque total score.

### Ghiasi review on stacking-sequence and blending continuity

Reference:

- Ghiasi et al., *Optimum stacking sequence design of composite materials Part II*  
  https://mdog.mcgill.ca/paper%20pdf%20to%20upload/Optimum%20stacking%20sequence%20design%20part2.pdf

Why it matters here:

- It provides additional background for blending/continuity constraints and patch transition management.
- It supports treating neighboring-patch continuity as a first-class manufacturability and structural-integrity concern rather than a cosmetic post-process rule.

### NASA laminate coupling reference

Reference:

- Nemeth, *Bending Boundary Layers in Laminated-Composite Circular Cylindrical Shells*  
  https://ntrs.nasa.gov/api/citations/20000116627/downloads/20000116627.pdf

Why it matters here:

- It gives a solid analytical basis for reading laminate anisotropy/coupling terms.
- It is the basis for the optional material-aware audit layer that monitors normalized indicators derived from A16/A26, the B matrix, and D16/D26.
- In the current implementation, these diagnostics are only enabled when a valid material card set is available.

## Implementation Boundaries

The external audit intentionally mixes two layers:

- orientation-only rules that work directly from the stacking matrix,
- material-aware rules that require validated ABD inputs.

This keeps the manual editor responsive for any solution while still allowing deeper CLT/ABD diagnostics when materials are present.

## Why The Editor Uses Deltas

A single edited swap can improve one rule and harm another. The editor therefore reports:

- baseline vs current rule scores,
- status deltas,
- finding-count deltas,
- localized narrative explanations,
- cell/row/panel highlights tied to the current audit.

That structure is deliberate: it makes tradeoffs explicit instead of hiding them behind one aggregate score.
