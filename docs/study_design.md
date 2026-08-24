# Frozen-before-results study design

## Primary benchmark

The primary benchmark is a closed-set, three-class disease-subtype classification task:

1. rust;
2. gray leaf spot;
3. leaf blight.

PlantVillage is the controlled source domain. Cropped-PlantDoc is the field-like target domain.
The PlantVillage controlled test set and PlantDoc target sets must contain the same normalized
three-class label universe before a domain-degradation value is calculated.

The term `leaf_blight` is deliberately syndrome-level until an appropriate domain expert confirms
whether PlantDoc's `Corn leaf blight` can be asserted to be Northern Leaf Blight. This mapping is a
blocking item for a frozen three-class benchmark.

## Target-data use policy

- `pd_pilot`: exploratory pipeline verification and early failure analysis.
- `pd_adaptation_train`: target-domain examples permitted for limited adaptation experiments.
- `pd_adaptation_val`: target-domain model selection for adaptation experiments only.
- `pd_final_test`: locked confirmatory evaluation. No tuning, threshold selection, augmentation
  design, exclusion based on model behaviour, or architecture selection may use this set.

Image quality and label audits may inspect all images before the split is frozen. After model
predictions exist, changes motivated by `pd_final_test` require a new independent confirmation set
and must be reported as exploratory.

## Primary outcomes

- Primary predictive metric: macro-F1.
- Secondary metrics: accuracy and per-class precision, recall, and F1.
- Reliability: confidence distributions and calibration in the publication-quality phase.
- Primary contrast: `macro_F1_controlled - macro_F1_field`, with a bootstrap confidence interval.
- Final stochastic comparisons: at least three independent training seeds.

## Split invariants

- PlantVillage: all images sharing an official leaf-group identifier remain in one partition.
- PlantDoc: all crops from one original parent image remain in one partition.
- Exact or confirmed near-duplicate groups remain in one partition.
- Cross-label duplicate candidates block freezing until reviewed.
- No test set is selected or modified based on model performance.

## Operational limitation

The primary benchmark contains no healthy or unknown class. It must not be presented as a complete
field diagnostic system. An operational classifier requires verified healthy field images and should
consider an abstention or out-of-distribution policy.

