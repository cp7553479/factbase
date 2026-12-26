# Can we resume the checkout release?

[中文](release-decision_CN.md) · [All guides](README.md)

A release is on hold. The engineer who paused it has gone off shift, and the next engineer remembers only the word “duplicates.” Here's how the team can leave a decision someone else can check, even as test results change.

Follow [Install](../README.md#install), then run these blocks in the same shell. This fictional incident uses a temporary project, a CSV file and the Python standard library.

## Leave a trail for the next shift

Write down what happened and the condition for resuming the release. Connect the decision to the incident that prompted it.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
printf '%s\n' 'Retrying checkout created duplicate orders.' > incident.md
printf '%s\n' 'Hold release until the retry suite has zero duplicates.' > decision.md
"$FB" register incident.md
"$FB" register decision.md
"$FB" add decision responds-to incident
```

The team now has two notes and a link from `decision` to `incident`. Start the next shift with that one remembered word.

```sh
"$FB" find duplicates --field body --json
"$FB" triples --subject decision --predicate responds-to --distinct object --json
"$FB" read incident --json
```

The search finds the decision. Following `responds-to` gives you `incident`. Its text explains how a checkout retry could create a second order.

## Check the latest test run

Two tests simulate a timeout and a disconnect. The suite writes a CSV with the number of duplicates in each case. Recreate that file and register a small [Python entity](../references/entities/python-entities.md) to sum the counts. Only run code you trust. A live read executes it with your permissions.

```sh
printf '%s\n' \
  'case,duplicates' \
  'timeout,2' \
  'disconnect,1' > retries.csv
printf '%s\n' \
  'import csv' \
  'FACTBASE_ENTITY = {"rdfs:label": "Duplicate orders"}' \
  'def get(context, params):' \
  '    with open("retries.csv") as rows:' \
  '        return {"duplicates": sum(int(row["duplicates"]) for row in csv.DictReader(rows))}' > duplicates.py
"$FB" register duplicates.py
"$FB" add decision monitors duplicates
"$FB" read duplicates --json
```

The result shows `data.duplicates` equal to 3. Registration reads the declaration. The live read calls `get` and opens the CSV in the project directory.

## Decide after the fix

Replace the CSV with the next run's results and check the release condition again.

```sh
printf '%s\n' 'case,duplicates' 'timeout,0' 'disconnect,0' > retries.csv
"$FB" read duplicates --json
"$FB" read decision --json
```

The count is now 0. The decision still says to hold until there are zero duplicates. The team can now record its decision to resume.

```sh
printf '%s\n' 'Retry suite passed with zero duplicates. Resume release.' > decision.md
"$FB" register decision.md
"$FB" read '@decision#1' --json
"$FB" read decision --json
```

The pinned read shows the original hold. The current note shows the release decision and still links to the incident and the metric. Both live counts came from the same Python revision. If you need to reproduce a particular run, keep its CSV and [record the result with a source](source-evidence-guide.md). Reading the Python file's history alone won't recover yesterday's data.
