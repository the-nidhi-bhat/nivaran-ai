# Research evidence for NIVARAN — citations, no invented results

These are **external publications** supporting design motivations, not evidence that NIVARAN has improved grievances or won a hackathon. Links were checked in web sources on 27 November 2026. Cite the original authors when making PPT claims. Research conclusions apply to studied contexts; do not generalize study metrics to all rural Indians.

## Core grievance and rural India evidence

1. **Chakraborty, Ahmad & Seth, ICTD 2017, _Findings from a Civil Society Mediated and Technology Assisted Grievance Redressal Model in Rural India_.** Case study of voice/community-mediated grievance processes; outcomes often required human follow-up and advocacy, not merely a helpline. Rationale for **Saathi**, escalation follow-up and **ProofLock**. Verified metadata: https://dblp.dagstuhl.de/rec/conf/ictd/0002AS17.html ; contextual research abstract: https://www.researchgate.net/publication/321140955_Findings_from_a_Civil_Society_Mediated_and_Technology_Assisted_Grievance_Redressal_Model_in_Rural_India

2. **Soni & Mitchell, 2022, _Women and digital government in rural India: Extending TAM with user assisted service_.** Examines Rajasthan eMitra kiosks and human-assisted digital government. Rationale for consent-based assisted **Saathi**, not an endorsement of a specific app: https://journals.sagepub.com/doi/10.3233/IP-200302

3. **Medhi and colleagues, ACM TOCHI 2011, _Designing Mobile Interfaces for Novice and Low-Literacy Users_.** Compares graphics, speech and text for novice users; tested graphical access worked well in studied tasks. Rationale for large icons, plain text and speech fallback: https://www.microsoft.com/en-us/research/publication/designing-mobile-interfaces-for-novice-and-low-literacy-users/

4. **IBM Research, 2013, _Contextualized spoken web browser for low literate users_.** Design/evaluation of speech+icon browser for low-literate users in rural India. Rationale for spoken guidance plus visual choices: https://research.ibm.com/publications/contextualized-spoken-web-browser-for-low-literate-users

5. **Cuendet, Medhi, Bali & Cutrell, CHI 2013, _VideoKheti: Making Video Content Accessible to Low-Literate and Novice Users_.** Multimodal interaction with rural farmers; highlights that speech alone is insufficient and careful usability testing is essential: https://www.microsoft.com/en-us/research/publication/videokheti-making-video-content-accessible-to-low-literate-and-novice-users/ ; free author PDF https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/Cuendet-CHI2013-VideoKheti-Final.pdf

6. **Microsoft Research, _Text-free User Interfaces for Illiterate and Semi-literate Users_.** Ethnographic design of graphical and voice-based interaction in low-literacy communities, supporting consistent help cues: https://www.microsoft.com/en-us/research/publication/text-free-user-interfaces-for-illiterate-and-semi-literate-users-2/

## Technical references / verification

7. **MDN, Service Worker API:** Offline-capable web shell: https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API
8. **MDN, IndexedDB API:** Persistent local drafts: https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API
9. **Next.js App Router documentation:** https://nextjs.org/docs/app
10. **FastAPI:** https://fastapi.tiangolo.com/
11. **LangGraph:** https://docs.langchain.com/oss/python/langgraph/overview
12. **Langfuse:** https://langfuse.com/docs

## Claims you CAN use in PPT

- "We designed assisted grievance intake because rural grievance studies indicate that technology-mediated reporting alone may not ensure adequate follow-up." [1]
- "Speech and icons have been studied for low-literate users in India, motivating our simple multilingual citizen UI." [3–5]
- "Rajasthan assisted digital-government studies support investigating guided access for citizens who struggle with portals." [2]
- "The NIVARAN *prototype* includes offline text draft save and resumed online submission. Its consent-gated local voice-transcription endpoint requires an available local model and citizen review; human multilingual accuracy remains unverified." [Your tested code and demo, not an external paper]

## Claims you MUST NOT make without your own measurements

- "NIVARAN reduces delays by 40%" / "our AI predicts deadlines with 95% accuracy" / "India has X false closures" / "the AI physically verifies the repair" — none of the cited studies prove these about NIVARAN.
- "The dataset covers all of India" — false; it is a 16-taluka synthetic Nanded demonstration.
- "Rural connectivity gaps necessarily mean PWA drafts work on every phone" — browser support and storage eviction differ. Test on intended devices.

## Research-informed evaluation plan

Test at least a few consenting, nonidentifiable novice users with synthetic scenarios; measure task completion without guidance, errors, time, comprehension of 'saved locally' versus 'submitted', language comprehension and trust in complaint statuses. Keep exact protocols, consent and results; label small samples exploratory, not statistically representative.
