# Find a patent from a fragment of a note

[中文](patent-lookup_CN.md) · [All guides](README.md)

Follow [Install](../README.md#install), then continue in the same shell.

A colleague remembers a lens assembly but has lost the patent number. Can you find the patent and show which portfolio it belongs to?

### Register the notes

Create a temporary project outside the checkout. These three fictional notes describe the company, its portfolio and the patent.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'rdfs:label: Alder Optics' 'rdf:type: company' 'region: West' '---' 'Alder Optics owns the portfolio.' > notes/alder.md
printf '%s\n' '---' 'rdfs:label: Patents' 'rdf:type: collection' '---' 'Portfolio includes P001.' > notes/patents.md
printf '%s\n' '---' 'rdfs:label: Lens' 'rdf:type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
```

Registration gives each note an ID. Here the filenames supply `alder`, `patents` and `lens`. The reminder about a missing `notes/README.md` is a suggestion to add a directory summary. You can continue without one.

### Find the number

```sh
"$FB" find assembly --field body --json
"$FB" read lens --json
```

`find` returns `lens` with the snippet `Lens assembly.` and `properties.serial` set to `P001`. `read` shows the full note.

## Follow a result

Record the two relationships described in the notes. Then ask how the company connects to the patent.

```sh
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" path alder lens --direction out --json
"$FB" read patents --json
```

The path runs from `alder` through `patents` to `lens`. The portfolio note says `Portfolio includes P001.` That line lets your colleague check the link you added.

Continue with [search and relationship queries](../references/retrieval/retrieval.md) in the same project.
