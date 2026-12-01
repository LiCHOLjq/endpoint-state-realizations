# Source archives and attribution

This distribution retains the original README and complete license documents inside each source ZIP. The Aarhus, Lazega and Vickers–Chan databases and their derived benchmark records carry Open Data Commons Open Database License 1.0, with contents under Database Contents License 1.0 as supplied.

The EU Air Transportation archive includes `fdl-1.3.txt`. Its README credits Cardillo, Gomez-Gardenes and Zanin (2013), grants the GNU Free Documentation License 1.3 or later for the document, and states additional dataset-use conditions. These cover reverse engineering of identifying information and comparative performance studies of transport actors. Consult the original README for the full notice. The benchmark uses anonymous integer IDs.

For each source the experiment takes the two largest undirected layers after removing loops and duplicate edges. It retains the sorted union of their incident vertex IDs. The shared graph snapshot contains 64 records from an alignment benchmark. This diffusion study uses the first record of each network and its two edge lists. The pair annotations play no role in the endpoint laws. Original license and README files also appear under the licenses directory, extracted byte for byte from the source archives.

| Network | Attribution requested by the source | Snapshot repository |
|---|---|---|
| CS-Aarhus | Matteo Magnani, Barbora Micenkova, and Luca Rossi. *Combinatorial Analysis of Multiple Networks* (2013). | [CoMuNeLab/CS-Aarhus](https://github.com/CoMuNeLab/CS-Aarhus) |
| Lazega Law Firm | Emmanuel Lazega. *The Collegial Phenomenon* (2001). Tom A. B. Snijders, Philippa E. Pattison, Garry L. Robins, and Mark S. Handcock. *New specifications for exponential random graph models* (2006). | [CoMuNeLab/Lazega-Law-Firm](https://github.com/CoMuNeLab/Lazega-Law-Firm) |
| Vickers–Chan | M. Vickers and S. Chan. *Representing Classroom Social Structure*. Melbourne, Victoria Institute of Secondary Education (1981). | [CoMuNeLab/Vickers-Chan-7th-Graders](https://github.com/CoMuNeLab/Vickers-Chan-7th-Graders) |
| EU Air Transportation | Alessio Cardillo et al. *Emergence of network features from multiplexity*. Scientific Reports 3, 1344 (2013). | [CoMuNeLab/EU-Air-Transportation-Multiplex](https://github.com/CoMuNeLab/EU-Air-Transportation-Multiplex) |

Archive and edge-file checksums determine the exact snapshot used here, including when an upstream default branch subsequently changes. [Input manifest](inputs.json)
