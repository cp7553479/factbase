# Working with a Factbase project

[中文](product-overview_CN.md) · [Documentation index](README.md)

Factbase is a local knowledge base for work you expect to revisit. It is useful when files alone have become hard to search across, or when a result needs to lead back to the records and sources behind it. A project can hold notes people read, structured values scripts can query, and relationships both can follow.

## Start with the material you have

Register selected files in the project directory. Each registered item has an ID you can use to look it up, link to it from another note, or refer to it from a script. For Markdown, keep the prose in the file and add fields when they help you find or compare entries. If a file changes, edit it with your usual tools and register it again to update the knowledge base.

You can start without defining a vocabulary. Add fields and types when the same distinction keeps coming up. For example, if several records report the same measure, give each amount a period and unit so a filter can distinguish them. Use a separate record when the item needs its own history, references, or links. See [Markdown and records](../references/entities/markdown-entities.md) and [measurement types](../references/modeling/observation-types.md).

## Decide what deserves its own record

| What you want to do later | Where to put it |
| --- | --- |
| Find a passage you remember writing | Leave it in the Markdown body and search the text |
| Filter, sort or compare items on the same terms | Add fields such as date, category, period or unit |
| Update a fact on its own, or cite it from several notes | Give it a separate record |
| Look up the most recent value again next week | Define a Python entry that reads from the source on demand |

Try the structure on one directory first. Register the directory's `README.md` to explain what the collection covers and where to start. That gives the next reader a useful entry point as the collection grows. See [writing a directory summary](../references/entities/directory-readme.md).

## Choose the connection the reader needs

Link to another item from the sentence where it matters if the next reader only needs to open the related material. Add a named relationship if you need to ask questions such as which records a decision depends on or which objects belong to a collection. Those relationships can be queried from either end and explored in the browser.

Add a reference when the location or version of the source matters. For an excerpt in a registered source, record the specific passage and its revision. For a public URL, include the location you used and keep a copy in the project if you need to preserve the wording. See the [source and reference guide](source-evidence-guide.md) for what Factbase records and what it leaves to you.

## Retrieve current information or reconstruct an earlier result

Use search to narrow the candidates. A text hit can show the matching passage and where it occurs. Open the record to read the full text, retrieve its fields, or check its source. To reproduce an earlier memo, read the revision that the memo actually used. Relationship queries show the current graph. If an old decision relies on a particular relationship, record it in the revision of the note that explains the decision.

A Python-backed entry can read a current value from a database or an input file. That value can change even when the entry's Python file stays the same. If you need to compare runs or recover an earlier value, save the reported value and keep the relevant input version. The [release decision example](release-decision.md) walks through that choice.

## Pick an interface and keep the project recoverable

The CLI is useful while collecting and looking up material. Use the Python SDK when the same queries belong in a script. The local browser is useful when someone needs to explore connections, read the original note, and review references by following links. Start with one interface and add the others when the work calls for them.

Back up the project files and `.factbase/facts.sqlite` together. If you use Git to share files, plan separately how to share the current knowledge base or its published output. Registration alone cannot reconstruct authored relationships and the revision history. See [project backups](../README.md#keep-a-project) and the [web server guide](../references/projects/web-server.md).

If your team needs a hosted workspace with accounts and access controls, arrange that on the platform where you share or publish the project. Factbase provides a browser for exploring the local project. Decide which source material can be shared before you publish it.

Choose [the setup guide](../README.md#install), [a worked example](README.md#worked-examples), or the [developer documentation](README.md#development-and-api).
