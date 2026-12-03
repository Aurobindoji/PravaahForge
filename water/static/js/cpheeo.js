// The main CPHEEO design guidelines of the water page (as the old app's "📘 CPHEEO"): 50 points in a window over the
// page - [Hindi, English, reference]; a { sec } entry is a heading. The text's <b>…</b> shown bold, everything else as
// text (no HTML taken from the data). The water program's own copy.
import { html, render } from "./html.js";
import { isEn, onLang } from "./i18n.js";

const $ = id => document.getElementById(id);
export const GUIDELINES = {
 "title": [
  "मुख्य CPHEEO डिज़ाइन मानक - पेयजल वितरण",
  "Main CPHEEO design guidelines - water distribution"
 ],
 "src": "CPHEEO Manual on Water Supply and Treatment Systems, Part A - Table 2.7 (planning & design norms), Chapters 5, 6",
 "note": [
  "पृष्ठ = manual PDF का पृष्ठ। यह सारांश है - DPR में मूल manual का हवाला दें।",
  "Page = page of the manual's PDF. A summary - cite the manual itself in the DPR."
 ],
 "items": [
  {
   "sec": [
    "नेटवर्क डिज़ाइन (1-40)",
    "Network design (1-40)"
   ]
  },
  [
   "<b>डिज़ाइन अवधि:</b> वितरण pipes और ESR अंतिम चरण (base year + 30 वर्ष) के लिए; मध्य चरण 15 वर्ष",
   "<b>Design period:</b> distribution pipes and ESRs for the ultimate stage (base year + 30 years); intermediate stage 15 years.",
   "Table 2.7 S.No.1, p168"
  ],
  [
   "<b>ज़मीन पहले से तय:</b> शहर के master plan में अगले 30 वर्ष या अधिक के लिए WTP, sump, ESR आदि की ज़मीन चिह्नित करें; न मिले तो पार्क / खेल मैदान जैसी जगह में",
   "<b>Land earmarked:</b> mark the land for WTPs, sumps, ESRs etc. in the city's master plan for the next 30 years or more; if none, in recreational land such as parks or stadiums.",
   "Table 2.7 S.No.2, p168"
  ],
  [
   "<b>प्रति व्यक्ति जल:</b> 10 लाख या अधिक आबादी वाले शहर 150 LPCD, उससे छोटे 135 LPCD",
   "<b>Per capita supply:</b> 150 LPCD for cities of 10 lakh or more, 135 LPCD below.",
   "Table 2.7 S.No.4, p169"
  ],
  [
   "<b>Floating population:</b> स्नान सुविधा सहित 45 LPCD, बिना 25 LPCD, केवल सार्वजनिक सुविधा 15 LPCD",
   "<b>Floating population:</b> 45 LPCD with bathing facilities, 25 without, 15 for public facilities only.",
   "Table 2.7 S.No.5, p170"
  ],
  [
   "<b>डिज़ाइन आबादी:</b> वार्ड-वार अनुमान, GIS land use से equivalent area - आवासीय 100%, सार्वजनिक 25%, उद्योग / कृषि 10%",
   "<b>Design population:</b> ward by ward, by the equivalent area of the GIS land use - residential 100%, public 25%, industry / agriculture 10%.",
   "2.8.1.24, p131"
  ],
  [
   "<b>हानियाँ:</b> वितरण में 10% से अधिक नहीं (भूजल सीधे वितरण में: कुल 11%)",
   "<b>Losses:</b> not more than 10% in distribution (ground water supplied directly: 11% in all).",
   "Table 2.7 S.No.6, p171"
  ],
  [
   "<b>कुल हानियाँ 15% तक:</b> headwork से WTP तक 1%, WTP में 3%, WTP से ESR तक 1% (पहला और तीसरा मिलाकर 2%; 20 km से लंबे हों तो 1% प्रति 10 km), वितरण में 10%",
   "<b>Total losses up to 15%:</b> headwork to WTP 1%, in the WTP 3%, WTP to the ESRs 1% (the first and third together 2%; over 20 km, 1% per 10 km), distribution 10%.",
   "Table 2.7 S.No.6, p171"
  ],
  [
   "<b>Peak factor:</b> शहरी वितरण network के लिए 2.5, आबादी चाहे जितनी हो (शहरी-ग्रामीण योजना के ग्रामीण भाग में 3); ESR तक transmission 22 घंटे के लिए",
   "<b>Peak factor:</b> 2.5 for an urban distribution network irrespective of population (3 in the rural part of urban-rural schemes); transmission up to the ESRs for 22 hours.",
   "Table 2.7 S.No.7, p172"
  ],
  [
   "<b>अग्निशमन माँग:</b> 100√P m³/दिन (P हज़ार में)",
   "<b>Fire demand:</b> 100√P m³/day (P in thousands).",
   "Table 2.7 S.No.13, p176"
  ],
  [
   "<b>ESR में अग्निशमन भंडार:</b> OZ की अग्निशमन आवश्यकता का एक-तिहाई टंकी में, सामान्य outlet उसके ऊपर रखें; तल में fire outlet; हर ESR पर दमकल की गाड़ियाँ भरने की व्यवस्था",
   "<b>Fire storage in the ESR:</b> one third of the OZ's fire requirement kept in the tank, the normal outlet just above it; a fire outlet at the bottom; filling of fire tenders at every ESR.",
   "Table 2.7 S.No.13, p176-177"
  ],
  [
   "<b>न्यूनतम व्यास:</b> 100 mm (पुराने 80 mm pipe रह सकते हैं)",
   "<b>Minimum diameter:</b> 100 mm (existing 80 mm pipes may stay).",
   "Table 2.7 S.No.8, p172"
  ],
  [
   "<b>पहाड़ी क्षेत्र:</b> नए primary pipe कम से कम 80 mm (पुराने 63 mm रह सकते हैं); संकरी गलियों के secondary pipe 32-63 mm",
   "<b>Hilly terrain:</b> new primary pipes at least 80 mm (existing 63 mm may stay); secondary pipes in narrow lanes 32-63 mm.",
   "Table 2.7 S.No.8, p172"
  ],
  [
   "<b>Residual head (ferrule पर):</b> Class I और II शहरों में सबसे ऊँचे node पर 17-21 m, अन्य शहरों में 12-15 m",
   "<b>Residual head at the ferrule:</b> 17-21 m at the highest node for Class I and II cities, 12-15 m for others.",
   "Table 2.7 S.No.10, p173"
  ],
  [
   "<b>पुरानी ESR की staging कम हो:</b> OZ उसकी क्षमता (अंतिम चरण की आबादी) जितना; outlet पर VFD pump, staging को suction head मानकर; टंकी सूखने पर pump बंद; critical node के sensor से नियंत्रण",
   "<b>Existing ESR with too little staging:</b> its OZ as large as its capacity serves (ultimate-stage population); a VFD pump at the outlet using the staging as suction head, stopping when the tank runs dry, run from a sensor at the critical node.",
   "Table 2.7 S.No.10, p173"
  ],
  [
   "<b>ESR क्षमता:</b> संतुलन भंडार = mass balance या OZ की अंतिम चरण की दैनिक माँग (fire के बिना) का 33%, जो अधिक हो (कम से कम 33%); <b>+ अग्निशमन भंडार</b> = OZ की अग्निशमन माँग का एक-तिहाई",
   "<b>ESR capacity:</b> balancing storage = mass balance or 33% of the OZ's ultimate-stage daily demand (without fire), the larger (at least 33%); <b>+ fire storage</b> = one third of the OZ's fire demand.",
   "Table 2.7 S.No.12, p175; S.No.13, p176"
  ],
  [
   "<b>ESR की पानी की अधिकतम गहराई (SWD):</b> 1 लाख लीटर तक 3 m; 10 लाख लीटर तक 4 m; उससे बड़ी 5 m",
   "<b>Maximum side water depth (SWD) of an ESR:</b> 3 m up to 1 lakh litres; 4 m up to 10 lakh litres; 5 m above.",
   "Table 2.7 S.No.12, p176"
  ],
  [
   "<b>बौनी / छोटी टंकियाँ न जोड़ें:</b> कम staging वाली छोटी ESR से न्यूनतम residual pressure नहीं मिलता",
   "<b>No dwarf / small ESRs:</b> small tanks of low staging cannot give the minimum residual pressure.",
   "p98, p102"
  ],
  [
   "<b>Pressure zones:</b> शहर को GIS contours से pressure zones में, फिर OZ में बाँटें; पुरानी टंकियों की सही सीमा तय करके बचे क्षेत्र में नई टंकियाँ",
   "<b>Pressure zones:</b> divide the city by GIS contours into pressure zones, then OZs; fix the optimum boundaries of the existing tanks first, plan new tanks in the area left over.",
   "2.8.1.9, p124; steps p140"
  ],
  [
   "<b>Operational Zone (OZ):</b> हर service reservoir का एक OZ; मैदानी क्षेत्र में 50,000 आबादी या 10,000 connections तक (पहाड़ी 30,000 / 6,000; घनी आबादी में औचित्य सहित 75,000-1,00,000)",
   "<b>Operational zone (OZ):</b> one OZ per service reservoir; up to 50,000 population or 10,000 connections in plain areas (hilly 30,000 / 6,000; dense areas 75,000-1,00,000 with justification).",
   "Table 2.7 S.No.20, p180; 2.8.1.9, p124"
  ],
  [
   "<b>OZ की सीमा:</b> सड़क, रेल लाइन, नाला जैसी प्राकृतिक सीमाओं और ढलान से; transmission / feeder mains ऐसे कि एक OZ में बड़ी रुकावट पर दूसरे OZ से आपूर्ति हो सके",
   "<b>OZ boundaries:</b> by natural features such as roads, railway lines and nallas, and the slope; transmission / feeder mains designed so that another OZ can make up a major disruption in one OZ.",
   "Table 2.7 S.No.18, p179-180"
  ],
  [
   "<b>OZ में ज़मीन का ढाल:</b> गैर-पहाड़ी क्षेत्र में 5 m तक",
   "<b>Ground within an OZ:</b> up to 5 m difference in non-hilly areas.",
   "Table 2.7 S.No.18, p180"
  ],
  [
   "<b>DMA:</b> मैदानी क्षेत्र में 500-3000 connections (पहाड़ी 300-1500); एक OZ में अधिकतम 4 DMA; हर DMA hydraulically अलग, एक inlet पर isolation valve, bulk meter और FCV",
   "<b>DMA:</b> 500-3000 connections in plain areas (hilly 300-1500); at most 4 DMAs per OZ; each DMA hydraulically discrete, one inlet with an isolation valve, bulk meter and FCV.",
   "Table 2.7 S.No.21, p181; 2.8.1.9, p124"
  ],
  [
   "<b>DMA को पानी:</b> नई टंकी में हर DMA का अलग outlet; ESR से DMA तक के common feeder से कोई consumer connection नहीं",
   "<b>Feeding the DMAs:</b> a separate outlet from a new tank for each DMA; no consumer connections from the common feeder between the ESR and the DMAs.",
   "Table 2.7 S.No.21, p181-182"
  ],
  [
   "<b>Isolation valves:</b> ऐसे लगाएँ कि मरम्मत के समय 50-250 connections (पहाड़ी में 50 तक) का हिस्सा ही बंद हो; इनसे sub-DMA भी बनते हैं",
   "<b>Isolation valves:</b> placed so that a repair shuts a segment of 50-250 connections only (up to 50 in hilly areas); they also form sub-DMAs.",
   "Table 2.7 S.No.30, p184"
  ],
  [
   "<b>Control valves:</b> पहाड़ी शहरों और नीचे बसे DMA में PRV; हर DMA के inlet पर dual solenoid वाला FCV, peak hour माँग पर set",
   "<b>Control valves:</b> PRVs in hilly cities and low-lying DMAs; an FCV with dual solenoid at each DMA inlet, set for the peak-hour demand.",
   "Table 2.7 S.No.26, p183"
  ],
  [
   "<b>Bulk meters:</b> headwork, WTP के inlet व outlet और हर DMA के प्रवेश पर; DMA के inlet पर न्यूनतम रात्रि प्रवाह से NRW पर नज़र",
   "<b>Bulk meters:</b> at the headwork, the WTP inlet and outlet and at the entry of every DMA; NRW watched by the minimum net night flow at the DMA inlet.",
   "Table 2.7 S.No.24, p182"
  ],
  [
   "<b>वेग:</b> 0.4-0.6 m/s उचित (न्यूनतम व्यास के कारण 0.3 m/s तक, scour सहित); अधिकतम 3 m/s (filtered water)",
   "<b>Velocity:</b> 0.4-0.6 m/s recommended (down to 0.3 m/s where the minimum diameter forces it, with scouring); maximum 3 m/s for filtered water.",
   "6.6 (i), (ii), p400"
  ],
  [
   "<b>Head loss:</b> Hazen-Williams सूत्र; minor losses friction का 10%",
   "<b>Head loss:</b> Hazen-Williams formula; minor losses 10% of friction.",
   "6.6 (vi), p400; Table 2.7 S.No.36, p187"
  ],
  [
   "<b>Transmission mains:</b> head loss gradient 10 m/km तक (पहाड़ी में अधिक हो सकता है), पर वेग 2.5 m/s से अधिक नहीं; हर ESR को उसकी design मात्रा",
   "<b>Transmission mains:</b> head loss gradient up to 10 m/km (more in hilly areas), but velocity not above 2.5 m/s; every ESR gets just its design quantity.",
   "Table 2.7 S.No.22, p182"
  ],
  [
   "<b>MBR / ZBR:</b> master balancing reservoir अंतिम माँग के 3 घंटे का; ग्रामीण zonal balancing reservoir अपने क्षेत्र की टंकियों की अंतिम माँग के 2 घंटे का",
   "<b>MBR / ZBR:</b> a master balancing reservoir for 3 hours of the ultimate demand; a rural zonal balancing reservoir for 2 hours of the ultimate demand of the tanks it commands.",
   "Table 2.7 S.No.29, p184"
  ],
  [
   "<b>Hydraulic model:</b> GIS आधारित; पूरे शहर के केवल दो model - वितरण और raw / treated transmission; हर node को GIS से elevation और माँग ('whole to the part')",
   "<b>Hydraulic model:</b> GIS based; only two models for the city - distribution and raw / treated transmission; every node given its elevation and demand from GIS ('whole to the part').",
   "Table 2.7 S.No.17, p179"
  ],
  [
   "<b>GIS mapping:</b> मौजूदा, प्रस्तावित और बने सभी ढाँचे का GIS नक्शा; वार्ड की सीमाएँ GIS से, माँग वार्ड-वार आबादी घनत्व से",
   "<b>GIS mapping:</b> all existing, proposed and executed infrastructure in GIS; ward boundaries from GIS for the demand by ward-wise population density.",
   "Table 2.7 S.No.14, p177"
  ],
  [
   "<b>Survey:</b> सड़कों के साथ ज़मीन के स्तर total station से (GIS निर्देशांक सहित) और उनसे GIS contours; समतल शहर में 3D stereo satellite से; घर-घर consumer survey, meters geo-tagged",
   "<b>Survey:</b> ground levels along the roads by total station (with GIS coordinates) and GIS contours from them; 3D stereo satellite where the city is flat; door-to-door consumer survey, meters geo-tagged.",
   "Table 2.7 S.No.39, 40, p188"
  ],
  [
   "<b>Pipe सामग्री:</b> pumping, transmission और DMA feeder mains preferably भीतरी lining वाले metallic pipes; non-metallic हों तो औचित्य सहित",
   "<b>Pipe material:</b> pumping, transmission and DMA feeder mains preferably metallic pipes with internal lining; non-metallic ones only with justification.",
   "Table 2.7 S.No.32, p185"
  ],
  [
   "<b>Pipe बिछाना:</b> न्यूनतम cover 0.9 m (या pipe के BIS code से); 80 / 100 mm pipe से 25 mm से बड़ा connection नहीं; pumping, transmission और DMA feeder mains से कोई connection नहीं",
   "<b>Laying pipes:</b> minimum cover 0.9 m (or per the pipe's BIS code); no connection above 25 mm from an 80 / 100 mm pipe; no service connections from pumping, transmission or DMA feeder mains.",
   "Table 2.7 S.No.33, p186"
  ],
  [
   "<b>6 m या चौड़ी सड़क:</b> pipeline सड़क के दोनों ओर, ताकि connection के लिए सड़क न काटनी पड़े",
   "<b>Roads 6 m wide or more:</b> pipelines on both sides, so that house connections need no road cutting.",
   "Table 2.7 S.No.34, p186"
  ],
  [
   "<b>Public stand post नहीं:</b> नए stand post नहीं; पुराने हटाकर meter वाले घरेलू connection, OZ-वार समयबद्ध कार्यक्रम से",
   "<b>No public stand posts:</b> no new ones; existing ones replaced by metered house connections in an OZ-wise time-bound programme.",
   "Table 2.7 S.No.9, p173"
  ],
  [
   "<b>घर की भूमिगत टंकी:</b> तीन मंज़िल तक के भवनों में प्रोत्साहित न करें; 24×7 आपूर्ति स्थिर होने पर मौजूदा टंकियाँ धीरे-धीरे हटाएँ",
   "<b>Consumer underground tanks:</b> not encouraged for buildings up to three storeys; existing ones removed gradually once 24×7 supply is stable.",
   "Table 2.7 S.No.35, p186-187"
  ],
  [
   "<b>24×7 दबावयुक्त आपूर्ति:</b> 100% consumer metering और telescopic tariff; हर DMA का water audit",
   "<b>24×7 pressurised supply:</b> 100% consumer metering with a telescopic tariff; a water audit of every DMA.",
   "p108; Fig. 2.13, p155"
  ],
  [
   "<b>CWR:</b> एक ESR को 3 से अधिक नलकूप भरें तो CWR अनिवार्य; CWR की क्षमता ESR का 25%",
   "<b>CWR:</b> mandatory when more than 3 tube wells fill one ESR; CWR capacity 25% of the ESR.",
   "rule beyond the manual; CPHEEO 2.8.1.17, p127 (25%)"
  ],
  {
   "sec": [
    "मैकेनिकल / इलेक्ट्रिकल (41-50)",
    "Mechanical / electrical (41-50)"
   ]
  },
  [
   "<b>Pumping machinery की अवधि:</b> नलकूप, WTP, CWR और pumping machinery मध्य चरण (base year + 15 वर्ष) के लिए; ज़मीन अंतिम चरण के लिए रखें",
   "<b>Period for machinery:</b> tube wells, WTPs, CWRs and pumping machinery for the intermediate stage (base year + 15 years); land kept for the ultimate stage.",
   "Table 2.7 S.No.1, p168"
  ],
  [
   "<b>Pumping station की जगह:</b> बाढ़ से मुक्त सूखी ज़मीन; pump / motor floor उच्चतम बाढ़ स्तर (HFL) से 1-2 m ऊपर; भारी वाहनों के लिए कम से कम 3 m चौड़ा रास्ता",
   "<b>Pumping station site:</b> dry land free from flooding; pump / motor floor 1-2 m above the high flood level (HFL); an approach at least 3 m clear for heavy vehicles.",
   "5.2.1, p307"
  ],
  [
   "<b>बिजली:</b> dedicated independent feeder; 63 / 100 kVA या अधिक भार पर substation; headwork और WTP के लिए 11 kV express feeder अनिवार्य; independent feeder न हो तो diesel generator standby (50 BHP तक के pumps के लिए generator)",
   "<b>Power:</b> a dedicated independent feeder; a substation for a load of 63 / 100 kVA or more; an 11 kV express feeder mandatory for headworks and WTPs; a diesel generator as standby where there is no independent feeder (generators for pumps up to 50 BHP).",
   "5.2.2, p307; Table 2.7 S.No.38, p188"
  ],
  [
   "<b>Pumps की संख्या:</b> एक working हो तो 1 + 1 standby; दो working हों तो 2 + 1 standby (बड़ी योजना 2 + 2); 25 MLD से छोटे में दो pumps औसत दैनिक प्रवाह के, या तीन pumps 50% के (2 working + 1 standby)",
   "<b>Number of pumps:</b> one working - 1 + 1 standby; two working - 2 + 1 standby (large schemes 2 + 2); below 25 MLD two pumps of the average daily discharge, or three of 50% each (2 working + 1 standby).",
   "5.7.5, p350"
  ],
  [
   "<b>Pump का चयन:</b> specific speed 38-68 (SI), 80 से अधिक कभी नहीं; बड़े संयंत्र में 980 rpm (अपवाद में 1,480; 2,900 केवल borewell submersible में); VT pump में 5 stage तक (अपवाद 10); centrifugal pump preferably double suction horizontal split casing; open well, intake और sump में submersible pump से बचें",
   "<b>Pump selection:</b> specific speed 38-68 (SI), never above 80; 980 rpm for large installations (1,480 in exceptions; 2,900 only for borewell submersibles); VT pumps up to 5 stages (10 in exceptions); centrifugal pumps preferably double-suction horizontal split casing; avoid submersibles in open wells, intakes and sumps.",
   "5.11, p358"
  ],
  [
   "<b>Motor rating:</b> pump bkW पर margin - 1.5 kW तक 50%; 1.5-3.7: 40%; 3.7-7.5: 30%; 7.5-15: 20%; 15-75: 15%; 75 kW से अधिक 10%; HWL पर अधिक प्रवाह में भी overload न हो",
   "<b>Motor rating:</b> margin over the pump bkW - up to 1.5 kW 50%; 1.5-3.7: 40%; 3.7-7.5: 30%; 7.5-15: 20%; 15-75: 15%; above 75 kW 10%; no overload even at the higher discharge with HWL.",
   "5.12, Table 5.6, p358-359"
  ],
  [
   "<b>Energy efficient motors:</b> IE2 न्यूनतम अनिवार्य; भारत में उपलब्ध सबसे ऊँचे स्तर (IE3 / IE4) की motor चुनें (IS 12615)",
   "<b>Energy-efficient motors:</b> IE2 is the mandatory minimum; select the highest level available in India (IE3 / IE4) (IS 12615).",
   "5.20.2, 5.20.3, p370"
  ],
  [
   "<b>प्रवाह नियंत्रण:</b> pump की गति बदलना (VFD) सबसे कुशल; valve से throttling में ऊर्जा व्यर्थ; अधिक static head वाले system में VFD सावधानी से (निर्माता से परामर्श)",
   "<b>Flow control:</b> changing the pump speed (VFD) is the most efficient; throttling with a valve wastes energy; VFDs with care where the static head is a large part of the total (consult the manufacturer).",
   "5.16.4, 5.16.5, p365-366"
  ],
  [
   "<b>Valves और surge:</b> 300 mm या बड़े delivery valve पर electric actuator; header और surge device के बीच NRV / DPCV व isolation valve; ऊँचे बिंदुओं पर air valve, हर एक के साथ isolation valve; surge protection 6.12 / 6.16 के अनुसार",
   "<b>Valves and surge:</b> an electric actuator on delivery valves of 300 mm and above; an NRV / DPCV and an isolation valve between the header and the surge device; air valves at high points, each with an isolation valve; surge protection as in 6.12 / 6.16.",
   "5.2.9.6, 5.2.10, p318"
  ],
  [
   "<b>Substation और panels:</b> switchboard के सामने कम से कम 915 mm (व्यवहार में लगभग 1.4 m), सिरों पर 750 mm का रास्ता; APFC panel; आपात के लिए DG set; lightning arresters; 1000 kVA या बड़े outdoor substation में circuit breaker भी",
   "<b>Substation and panels:</b> at least 915 mm clear in front of a switchboard (about 1.4 m in practice), a 750 mm passage at the ends; APFC panels; DG sets for emergencies; lightning arresters; circuit breakers too in outdoor substations of 1000 kVA and above.",
   "5.2.11, p318-319"
  ]
 ]
};

const say = p => (isEn() ? p[1] : p[0]);
// "<b>x</b> y" -> [bold x, plain y]: the data's only markup
function rich(s) {
  const out = [];
  String(s).split(/(<b>.*?<\/b>)/).forEach(part => {
    const m = /^<b>(.*)<\/b>$/.exec(part);
    if (m) out.push(html`<b>${m[1]}</b>`); else if (part) out.push(html`${part}`);
  });
  return out;
}

function box() {
  let g = $("cpheeo");
  if (!g) {
    g = document.createElement("div");
    g.id = "cpheeo";
    g.className = "gwin";
    g.hidden = true;
    g.setAttribute("role", "dialog");
    document.body.append(g);
    g.addEventListener("click", e => { if (e.target === g || e.target.closest("[data-cclose]")) hide(); });
  }
  const G = GUIDELINES;
  let k = 0;
  render(g, html`<div class="gbox"><div class="ghead"><b>${say(G.title)}</b><span class="grow"></span>
      <button class="small" data-cclose title="Esc">✕</button></div>
    <div class="gbody"><p class="hint">${G.src}</p><p class="hint">${say(G.note)}</p>
      <ol class="cpl">${G.items.map(it => it.sec ? html`<li class="csec">${say(it.sec)}</li>`
        : html`<li value="${++k}"><span>${rich(say(it))}</span>${it[2] ? html` <span class="cref">${it[2]}</span>` : ""}</li>`)}</ol>
      <div class="row"><button class="small" data-cclose>${say(["बंद करें", "Close"])}</button></div></div></div>`);
  return g;
}
function show() { const g = box(); g.hidden = false; g.querySelector(".gbody").scrollTop = 0; }
function hide() { if ($("cpheeo")) $("cpheeo").hidden = true; }
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("cpheeo") && !$("cpheeo").hidden) hide(); });
$("cpheeobtn").onclick = () => ($("cpheeo") && !$("cpheeo").hidden ? hide() : show());
onLang(() => { if ($("cpheeo") && !$("cpheeo").hidden) box(); });
