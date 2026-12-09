# Using NeuroOS in GitHub Actions

Run NeuroOS connectome checks automatically on every pull request or release, uploading `report.html`, `report.pdf`, and `report.json` as build artifacts and posting status labels to the workflow job summary.

## Example Workflow (`.github/workflows/neuroos.yml`)

```yaml
name: Connectome Robustness Check
on: [pull_request]

jobs:
  neuroos-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run NeuroOS circuit comparison
        uses: donti507/neuroos@main
        with:
          edges-a: data/connectome_a/edges.csv
          edges-b: data/connectome_b/edges.csv
          out-dir: neuroos-report
          artifact-name: neuroos-report
```

## Running `neuroos report --pdf`

Pass `model-command` to run a compass robustness report instead of `compare`:

```yaml
      - name: Run NeuroOS compass report
        uses: donti507/neuroos@main
        with:
          model-command: |
            neuroos fetch-data
            neuroos report --source "mcns|neuron|0|0.5" --target fafb --pdf --out neuroos-report
          out-dir: neuroos-report
```
