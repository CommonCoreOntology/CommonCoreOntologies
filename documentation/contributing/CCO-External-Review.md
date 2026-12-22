# Submit an ontology for CCO review

[Submit a version](https://github.com/CommonCoreOntology/CommonCoreOntologies/issues/new?template=external-extension-review.yml) · [Follow open reviews](https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aopen%20label%3Aexternal-review) · [Read past decisions](https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aclosed%20label%3Aexternal-review)

Use **Candidate ontology review** to ask the CCO team to evaluate a specific version of an externally maintained ontology for inclusion in a future CCO release listing. The review can cover an extension of CCO or a mapping to CCO.

Keep your ontology, mappings and tests in your own repository. CCO publishes links, review findings and the outcome. You can submit a version without opening a pull request or uploading any files to CCO.

## What to submit

1. **Identify the version.** Give the project name and release tag or commit. Link to the exact ontology file at that revision, its license and the maintainer. A link to a moving branch can change while the review is underway.
2. **Explain the relationship to CCO.** Name the CCO version and modules you use. Link to the relevant axioms or mappings and explain what they let users do.
3. **Show how to check it.** Link to the import instructions, SPARQL checks and expected results. Give one inference you expect and a similar one that should not follow.

For example, suppose your ontology defines a research institute as a kind of CCO Organization. A query for organizations should return a research institute. It should not return a researcher solely because the researcher works there.

## Follow the review

GitHub adds `external-review` to keep your issue in **Candidate ontology reviews**. It stays on the issue after closure so you can find past decisions. Each open submission also has one status label. Select a status below to see all candidates at that stage.

| Status | Who acts next | What happens |
|---|---|---|
| [`review:submitted`][submitted] | CCO maintainer | Checks the links and assigns a reviewer. |
| [`review:in-progress`][in-progress] | CCO reviewer | Checks the imports, consistency, expected inferences and relationship to CCO. Posts findings in the issue. |
| [`review:changes-requested`][changes-requested] | Submitter | Responds to the reviewer’s specific questions or supplies a revised version. |
| [`review:ready-for-decision`][ready-for-decision] | CCO team | Publishes the recommendation and identifies the release review window. A decision is pending. |

The form applies `review:submitted` automatically. The reviewer replaces the status as work progresses and comments on what happens next. You can follow the review without managing labels yourself.

If changes are requested, reply in the same issue. Make revisions in your repository, link the new commit and summarize what changed. Leave the original link in place. The reviewer moves the issue back to `review:in-progress` when checking the revision.

The Governance Board reviews proposed release changes during the regular two-week window. The time needed to evaluate an individual submission can vary.

## Find the outcome

When the review ends, the maintainer removes the status label, replaces `[Review]` in the title with **[Accepted]**, **[Declined]** or **[Withdrawn]**, and closes the issue. The closing comment records the exact versions, the scope of the decision and the reasons. This lets you see the outcome in the issue list and read the explanation in the thread.

An accepted listing identifies the tested versions and links to the external files. A reviewed mapping applies only to the correspondences listed in the decision. For a later version, open a new review and link the previous decision.

For a change to CCO itself, [open a CCO issue](https://github.com/CommonCoreOntology/CommonCoreOntologies/issues/new?template=cco-issue.yml). For an early idea or a question about scope, [start a discussion](https://github.com/CommonCoreOntology/CommonCoreOntologies/discussions).

[submitted]: https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aopen%20label%3Aexternal-review%20label%3A%22review%3Asubmitted%22
[in-progress]: https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aopen%20label%3Aexternal-review%20label%3A%22review%3Ain-progress%22
[changes-requested]: https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aopen%20label%3Aexternal-review%20label%3A%22review%3Achanges-requested%22
[ready-for-decision]: https://github.com/CommonCoreOntology/CommonCoreOntologies/issues?q=is%3Aissue%20is%3Aopen%20label%3Aexternal-review%20label%3A%22review%3Aready-for-decision%22
