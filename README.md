## CCO 3.0 — Community Review of Proposed Revisions

We are preparing for the December 31, 2026 release of the Common Core Ontologies (CCO) 3.0 and invite members of the ontology community to review the proposed revisions.

### [Participate in the CCO 3.0 Community Review](https://github.com/CommonCoreOntology/CommonCoreOntologies/discussions/966)

The discussion linked above will serve as the central location for tracking proposed revisions, associated pull requests, relevant historical discussions, supporting documentation, and review outcomes.

Major areas of revision include:

- Information content entities and the representation of aboutness.
- Representation of information concerning entities and processes that may never exist.
- Measurement modeling and interoperability with QUDT.
- Geospatial modeling and interoperability with GeoSPARQL.
- Generically dependent continuants, roles, and the grounding of realizable entities.
- Ontology alignments and independently maintained extensions.
- Automated quality control, design patterns, and supporting documentation.

### Review Timeline

| Date | Activity |
|---|---|
| December 20, 2026 | Publication of proposed revisions for community review |
| December 29, 2026, at noon Eastern | Requested deadline for general review comments |
| December 30, 2026 | Final review and release preparation |
| December 31, 2026 | Planned release of CCO 3.0 |

### Migration Guidance

CCO 3.0 represents the first of two planned waves of major structural revisions. CCO 4.0 is currently scheduled for **June 30, 2027**.

The CCO Governance Board recommends that users who require stability in their implementations wait until the release of CCO 4.0 before undertaking a general migration.

- [Current stable release — CCO 2.2](https://github.com/CommonCoreOntology/CommonCoreOntologies/releases/tag/v2.2)
- [Current development branch](https://github.com/CommonCoreOntology/CommonCoreOntologies/tree/develop)
- [CCO Modernization Brief](https://github.com/CommonCoreOntology/CommonCoreOntologies/blob/develop/documentation/user-guides/Beverley%20-%20P%26G%20CCO%20Modernization%20Brief.pptx)

### Modernization Roadmap

<img width="990" height="530" alt="image" src="https://github.com/user-attachments/assets/01ad7d63-26e4-4bbe-8a45-19fd5b2946ab" />

## What is CCO?

The Common Core Ontologies (CCO) is a widely-used suite of eleven ontologies that consist of logically well-defined generic terms and relations among them reflecting entities across all domains of interest. 

These eleven ontologies constitute a [mid-level ontology](https://arxiv.org/abs/2404.17757) that extends from the [Basic Formal Ontology (BFO)](https://github.com/bfo-ontology/BFO-2020), an [ISO-standard](https://www.iso.org/standard/71954.html) top-level ontology. Whereas BFO represents only the most generic entities and relations, CCO contains classes that users will find common across data sets in many domains. Such classes include, for example, person, facility, date, employment, nickname, and measurement. 

Both BFO and CCO have been directed for use as ["baseline standards"](https://dailynous.com/wp-content/uploads/2024/03/memo-dod-applied-ontology.pdf) for formal ontology development across the United States Department of Defense and Intelligence Community; see press release from UBNow [here](https://www.buffalo.edu/ubnow/stories/2024/03/ontology-defense.html).

CCO is currently being evaluated as a mid-level ontology standard by the IEEE Standards Association under [PAR3195.1](https://standards.ieee.org/ieee/3195.1/11026/). 

CCO itself is not intended to grow indefinitely by including content that is proper to particular domains. Users are encouraged to create their own domain extensions with content particular to those domains and publish these ontologies for re-use by others. 

## Contributing

Users may find the current release files for [CCO here](https://github.com/CommonCoreOntology/CommonCoreOntologies/releases/latest).

Developers may clone this repository and directly import AllCoreOntology.ttl in an ontology editor such as [Protégé](https://protege.stanford.edu/) to generate the merged version of the eleven CCO ontologies. Those who wish to forego managing imports may find a merged version of the files at `src/cco-merged/`

Instructions and guidelines for contributors can be found [here](https://github.com/CommonCoreOntology/CommonCoreOntologies/tree/develop/documentation/contributing).

Users who wish to view the content of CCO in a web browser may view the current CCO release on the [Industrial Ontology Portal viewer](https://industryportal.enit.fr/ontologies/CCO).

For information regarding the management of CCO, tutorials, lists of projects that extend CCO, associated research, standards activities in the IEEE, and more, please navigate to the [CCO home page](https://commoncoreontology.github.io/cco-webpage/).

For bug fixes, developed suggestions for improvement, or minor updates, please open an issue using the template [here](https://github.com/CommonCoreOntology/CommonCoreOntologies/issues).

For more open-ended discussion, general questions, or compliments, please navigate to the discussion board [here](https://github.com/CommonCoreOntology/CommonCoreOntologies/discussions).

## Who Oversees CCO Today?

CCO is overseen by a governance board and a developers group. Our members come from academia, government, US national laboratories, and commercial industry. We offer multiple forums for feedback and discussion. 

For more information about the governance of CCO, please navigate to the [Common Core Ontologies home page.](https://commoncoreontology.github.io/cco-webpage/board/)

## The Common Core Ontologies

- **Geospatial Ontology** - An ontology whose scope is the representation of sites, spatial regions, and other entities, especially those that are located near the surface of Earth, as well as the relations that hold between them.
- **Information Entity Ontology** - An ontology whose scope is the representation of generic types of information as well as the relationships between information and other entities.
- **Event Ontology** - An ontology whose scope is the representation of processual entities, especially those performed by agents, that occur within multiple domains.
- **Time Ontology**	- An ontology whose scope is the representation of temporal regions and the relations that hold between them.
- **Agent Ontology** - An ontology whose scope is the representation of agents, especially persons and organizations, and their roles.
- **Quality Ontology**	- An ontology whose scope is the representation of attributes of entities, especially qualities, realizable entities, and process profiles.
- **Units of Measure Ontology**	- An ontology whose scope is the representation of standard measurement units that are used to measure various attributes of entities.
- **Currency Unit Ontology** - An ontology whose scope is the representation of currencies that countries issue and use.
- **Facility Ontology** - An ontology whose scope is the representation of buildings and campuses that are designed to serve some specific purpose and are common to multiple domains.
- **Artifact Ontology**	- An ontology whose scope is the representation of artifacts that are common to multiple domains, along with their models, specifications, and functions.
- **Extended Relation Ontology** - An ontology whose scope is the representation of the relations that hold between entities at the level of the mid-level Common Core Ontologies.

## Independently maintained extensions

Development of these three ontologies takes place outside the CommonCoreOntology GitHub organization.

| Project | Development file | Published file | August 13, 2026 snapshot |
|---|---|---|---|
| [Barcode Ontology](https://github.com/johnbeve/Barcode-Ontology) | [src/BarcodeOntology.ttl](https://github.com/johnbeve/Barcode-Ontology/blob/main/src/BarcodeOntology.ttl) | [Turtle](src/cco-iris/BarcodeOntology.ttl) | [Turtle](src/cco-iris/2026-08-13/BarcodeOntology.ttl) |
| [Familial Relations Ontology](https://github.com/johnbeve/Familial-Relations-Ontology) | [src/FamilialRelationsOntology.ttl](https://github.com/johnbeve/Familial-Relations-Ontology/blob/main/src/FamilialRelationsOntology.ttl) | [Turtle](src/cco-iris/FamilialRelationsOntology.ttl) | [Turtle](src/cco-iris/2026-08-13/FamilialRelationsOntology.ttl) |
| [Modal Relation Ontology (MRO)](https://github.com/johnbeve/Modal-Relations-Ontology) | [src/ModalRelationOntology.ttl](https://github.com/johnbeve/Modal-Relations-Ontology/blob/main/src/ModalRelationOntology.ttl) | [Turtle](src/cco-iris/ModalRelationOntology.ttl) | [Turtle](src/cco-iris/2026-08-13/ModalRelationOntology.ttl) |

Keep existing ontology and term IRIs. If your project reads a development file
directly, update the catalog entry, raw URL or file path to use the corresponding
repository. A published file can differ from the development source.
To reproduce an older build, keep its exact source revision and dependencies.

The CCO build no longer generates MRO. For a local preview, see the
[MRO build instructions](https://github.com/johnbeve/Modal-Relations-Ontology#build-a-local-preview).
The additions file and generator scripts live in that repository.

## The Contents of this Repository

* **documentation** - Contains contributor guidance, design patterns, user guides, and historical documentation.
	* **archive** 
		* **legacy documentation** - Contains documentation concerning previous versions of CCO, a list of obsoleted terms, changefiles for releases, as well as xlsx glossaries for each previous release. 
		* **previous-versions** - Contains previous releases of CCO, beginning with version 1.3. 
	* **contributing** 
		* **contributing** - Contains guidance for making contributions to the CCO repository.
		* **github overview** - Contains guidance for using git and Github with Visual Studio Code, command lines, and GitHub Desktop.
	* **design patterns** - Contains common design patterns for CCO, motivated by specific use cases, characterized by competency questions, and accompanied by serialization in RDF.  
	* **images** - Contains images used in this repository.
	* **user guides** - Contains user guides for: ontology developers, software developers and subject matter experts.
* **src**
	* **cco-merged** - Contains the current CCO merged release file and an import file that is used to generate the merged CCO file. 
	* **cco-modules** - Contains versions of the 11 CCO modules.
	* **cco-iris** - Contains published ontology and term documents, including dated ontology snapshots.
* **.github** 	- This directory contains files needed to support automated GitHub actions. 
	* **deployment** 	
		* **sparql** - Contains sparql files used in quality control checks during the development process. 
		* **ontology-diff-files** - Contains ontology-diff-files, which Mark can tell you more about. 
		* **mappings** - Contains mappings between content in CCO and other ontologies. 
	* **templates** - Contains templates used to create issues and discussion topics. 
	* **workflows** - Contains release management files needed for GitHub Actions. 

---

**[Website]([https://commoncoreontology.github.io/cco-webpage/)** | **[Contact Us](mailto:info@ncornetwork.org)**

![GitHub Repo Views](https://komarev.com/ghpvc/?username=CommonCoreOntology&style=flat-square)
