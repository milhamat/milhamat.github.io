/* =====================================================================
   RESEARCH & PUBLICATIONS
   Publications are imported AUTOMATICALLY every week from Google Scholar
   and OpenAlex into assets/js/publications.js (GitHub Actions workflow
   .github/workflows/update-publications.yml). Use this file to:
     - add things the databases don't have (e.g. the master's thesis below),
     - correct or enrich an imported paper: add an item with the SAME title —
       your fields (type, venue, pdf, code, abstract, award…) win,
     - hide an imported item: put its title or DOI in `hide`.

   Text can be a plain string or { en: "...", id: "..." }.
   Your own name is highlighted automatically in the author list.
   ===================================================================== */

window.RESEARCH = {
  /* The name (or names) to highlight in author lists */
  me: ["Muhammad Ilham Ashiddiq Tresnawan", "M. I. A. Tresnawan", "MIA Tresnawan", "M I A Tresnawan", "Tresnawan"],

  /* Titles or DOIs of imported items to leave out */
  hide: [],

  /* Research profile links — fill in the url to show a button; leave "" to hide */
  profiles: [
    { label: "Google Scholar", url: "https://scholar.google.com/citations?user=vX6Hmt0AAAAJ" },
    { label: "SINTA", url: "" },
    { label: "ORCID", url: "" },
    { label: "OpenAlex", url: "https://openalex.org/A5023718475" },
    { label: "ResearchGate", url: "" },
    { label: "Scopus", url: "" }
  ],

  /* Research interests (shown as chips) */
  interests: ["Few-Shot Learning", "Defect Detection", "Image Augmentation", "Computer Vision", "Machine Learning"],

  /* Manual items and corrections — the site sorts everything by year.

     type:   "journal" | "conference" | "thesis" | "book" | "preprint" | "software" | "grant" | "other"
     status: optional, e.g. "In review", "Accepted", "In press"
     links:  doi (just the 10.xxxx/... part), url, pdf (link or file in assets/research/), code
  */
  items: [
    {
      year: 2023,
      type: "thesis",
      title: "Steel Surface Defect Classification using Few-Shot Learning",
      authors: ["Muhammad Ilham Ashiddiq Tresnawan"],
      venue: { en: "Master's thesis, Ming Chi University of Technology, Taiwan", id: "Tesis magister, Ming Chi University of Technology, Taiwan" },
      url: "https://ndltd.ncl.edu.tw/cgi-bin/gs32/gsweb.cgi?o=dnclcdr&s=id=%22111MIT00657015%22.&searchmode=basic",
      tags: ["Few-Shot Learning", "Defect Detection", "NEU Dataset"],
      abstract: {
        en: "Defect detection is a fundamental requirement of manufacturing, but deep-learning quality control normally needs large labelled datasets. This thesis applies few-shot learning to the NEU steel-surface defect dataset to identify defect types from only a few samples, and examines how the limited class diversity of the dataset affects few-shot performance.",
        id: "Deteksi cacat adalah kebutuhan mendasar manufaktur, namun quality control berbasis deep learning umumnya membutuhkan dataset berlabel yang besar. Tesis ini menerapkan few-shot learning pada dataset cacat permukaan baja NEU untuk mengenali jenis cacat hanya dari sedikit sampel, serta mengkaji pengaruh keterbatasan keragaman kelas dataset terhadap performa few-shot."
      }
    },
    {
      /* correction for the imported 2019 record (OpenAlex has no venue for it) */
      title: "Perancangan dan Pembuatan Prototipe Alat Pendeteksi Gas dan Api Berbasis Android",
      type: "thesis",
      venue: { en: "Bachelor's thesis, Universitas Internasional Batam", id: "Skripsi, Universitas Internasional Batam" }
    }

    /* Copy this template for each new item (remove the comment markers):
    ,{
      year: 2025,
      type: "journal",
      title: "Paper title",
      authors: ["First Author", "Muhammad Ilham Ashiddiq Tresnawan", "Third Author"],
      venue: "Journal name, Vol. 10, No. 2, pp. 1–10",
      status: "",
      doi: "10.1234/abcd.2025.001",
      url: "",
      pdf: "",
      code: "",
      award: "",
      tags: ["Keyword 1", "Keyword 2"],
      abstract: { en: "...", id: "..." }
    }
    */
  ]
};
