# Anatomy data license

Derived from the Male CNS connectome (male-cns:v1.0, neuPrint), licensed CC BY 4.0. https://male-cns.janelia.org

Changes: selected the 434 neurons of the NeuroOS compass model; converted 8 nm voxels to micrometers; simplified degree-2 skeleton paths with 0.5 um tolerance; region meshes decimated for display.
Simulation brightness is a model overlay, not recorded activity.

The skeleton view displays patches of the simplified Male CNS surfaces around estimated soma locations. These are geometric estimates. The extraction samples the skeleton centerline, measures opposing surface walls in three axes and retains the thickest sampled region per neuron. Regenerate the region table with `node site/tools/extract-somata.mjs`.
