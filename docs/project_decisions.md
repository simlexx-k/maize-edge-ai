# Open project decisions

These items require researcher input and should not be guessed by the implementation.

## Repository identity

The Git repository is initialized on `main`, but the initial commit is intentionally pending because
no author name or email is configured. Configure the intended scholarly identity before committing.

## Code license and citation metadata

Choose the project code license and provide the author name, affiliation, and optional ORCID before
adding `LICENSE` and `CITATION.cff`. Dataset licenses remain separate from the code license.

## Disease-label authority

Identify the agronomist, extension officer, or plant pathologist who will adjudicate the PlantDoc
leaf-blight mapping and uncertain images. Record the reviewer's role and the decision date without
publishing unnecessary personal information.

## Confirmatory data lock

After review and validation pass, explicitly approve `maize-edge freeze-splits --confirm`. Once the
final target manifest has informed model results, it must not be silently regenerated.

