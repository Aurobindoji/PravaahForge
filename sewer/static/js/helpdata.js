// The sewer page's help texts (help.js shows them): the hover tips of the buttons / fields, the page tour's steps and
// the step-by-step guide - each text [Hindi, English]. Public text: what a field is, why, its default - never where a
// rule or a default comes from. The sewer program's own copy.

// [selector, hi, en]: the title of the elements that have none of their own (a label[for] gets its field's tip too)
export const TIPS = [
  // header
  ["#lang", "भाषा: हिंदी ↔ English (सब खाने, सूचियाँ और संदेश)", "Language: Hindi ↔ English (every field, list and message)"],
  ["#guidebtn", "पूरी मार्गदर्शिका: हर चरण का क्रम और हर खाना - क्या, क्यों, default", "The full guide: the order of every step and every field - what, why, its default"],
  ["#tourbtn", "Page का tour: हर हिस्सा किस लिए (1 मिनट)", "The page tour: what each part is for (a minute)"],
  // project
  ["#pname", "Project का नाम - project और उसकी output files इसी नाम से सहेजी जाती हैं", "The project's name - the project and its output files are kept under it"],
  ["#plist", "पहले सहेजे projects; चुनकर \"खोलें\"", "The saved projects; pick one and \"Open\""],
  ["#popen", "चुना project खोलें - drawing / network, आख़िरी zoning और design वापस आते हैं", "Open the chosen project - its drawing / network, last zoning and design come back"],
  ["label:has(> #kmlfile)", "KML / KMZ file (जैसे Google Earth से) खोलें - सड़कें, boundary, वार्ड + आबादी, spot levels, STP नक्शे पर आ जाते हैं", "Open a KML / KMZ file (e.g. from Google Earth) - its roads, boundary, wards + population, spot levels, STP come onto the map"],
  // DXF
  ["label:has(> #dxffile)", "मौजूदा sewer network की AutoCAD DXF drawing चुनें - फिर उसकी layers चुनकर network निकालें", "Pick an AutoCAD DXF drawing of an existing sewer network - then choose its layers and read the network"],
  ["#epsg", "Drawing के coordinates किस UTM zone के हैं; Local = नक्शे के बिना, केवल drawing", "The UTM zone of the drawing's coordinates; Local = no map, the drawing only"],
  ["#laybox", "हर layer पर टिक: sewers की लाइनें, manholes के निशान / नाम, और GL के texts", "Tick each layer: the sewers' lines, the manholes' marks / names, and the GL texts"],
  ["#dnpre", "Drawing में नाम न हो तो manholes के बने नामों का prefix (MH- = MH-1, MH-2 …)", "The prefix of the names made for manholes the drawing does not name (MH- = MH-1, MH-2 …)"],
  ["#dppre", "Sewers के बने नामों का prefix (CO- = CO-1, CO-2 …)", "The prefix of the names made for the sewers (CO- = CO-1, CO-2 …)"],
  ["#dxfimport", "चुनी layers से network बनाएँ: manholes, sewers, नाम, GL - गड़बड़ियाँ नीचे की सूची में", "Make the network from the chosen layers: manholes, sewers, names, GL - the problems in the list below"],
  ["#dxfroads", "Survey drawing की सड़क-केंद्र रेखाओं से layout बनाएँ (network नहीं, सड़कें)", "Make a layout from a survey drawing's road centrelines (roads, not a network)"],
  ["#netrepair", "अपने-आप सुधार: छोटे gaps जोड़ना, T-joint पर तोड़ना, loops काटना, खाली GL भरना - Undo से वापस", "Automatic repair: join small gaps, split at T-joints, cut loops, fill missing GLs - Undo takes it back"],
  ["#netundo", "पिछला बदलाव वापस लें", "Undo the last change"],
  ["#rnbtn", "ऊपर लिखे prefix से नाम बदलें", "Rename with the prefixes written before it"],
  ["#netlabels", "Drawing के पास लिखे level texts से manholes का GL भरें", "Fill the manholes' GL from the level texts written beside them in the drawing"],
  ["#netsug", "Drawing के labels से सुझाए नाम / GL सब manholes पर लगाएँ", "Give every manhole the name / GL suggested from the drawing's labels"],
  ["[data-mode=select]", "चुनें: manhole / sewer पर click करके उसका ब्योरा देखें और बदलें (outfall भी)", "Select: click a manhole / sewer to see and change it (the outfall too)"],
  ["[data-mode=move]", "Manhole पर click, फिर नई जगह click - उसके sewers साथ चलते हैं", "Click a manhole, then its new place - its sewers follow"],
  ["[data-mode=connect]", "दो manholes पर बारी-बारी click करके उनके बीच नया sewer", "Click two manholes one after the other to join them with a new sewer"],
  ["[data-mode=merge]", "दो manholes पर बारी-बारी click: दूसरा पहले में मिल जाता है", "Click two manholes one after the other: the second goes into the first"],
  ["[data-mode=split]", "Sewer पर जहाँ click करें वहाँ नया manhole डालकर उसे दो में तोड़ें", "Click on a sewer to put a new manhole there and cut it in two"],
  ["[data-mode=place]", "पूरे network को सरकाएँ: एक जगह click, फिर जहाँ वह जगह होनी चाहिए", "Shift the whole network: click a place, then where that place should be"],
  ["#issues", "Network की गड़बड़ियाँ: click = नक्शे पर वहाँ; ✓ = जाँच ली", "The network's problems: click = there on the map; ✓ = checked"],
  // layout
  ["#glmode", "Manholes का GL कहाँ से: खींचे spot levels से (TIN), या सब जगह एक ही मान (केवल मोटा अनुमान)", "Where the manholes' GL comes from: the spot levels drawn (TIN), or one value everywhere (a rough guess only)"],
  ["#flatgl", "सब manholes का एक ही GL (m)", "One GL (m) for every manhole"],
  ["#spacing", "लंबी सड़क पर इतनी दूरी (m) पर भी manhole; 0 = केवल सड़कों के मिलने और मोड़ / सिरों पर", "A manhole also every this many m along a long road; 0 = only where roads meet, bend or end"],
  ["#lnpre", "Layout के manholes के नाम का prefix", "The prefix of the layout's manhole names"],
  ["#lppre", "Layout के sewers के नाम का prefix", "The prefix of the layout's sewer names"],
  ["[data-dk=road]", "सड़क की केंद्र-रेखा खींचें - हर click एक बिंदु; आख़िरी बिंदु पर फिर click या Enter से पूरा। Layout इन्हीं सड़कों पर बनता है", "Draw a road centreline - every click a point; click the last point again or Enter to finish. The layout is made on these roads"],
  ["[data-dk=boundary]", "Project की सीमा (polygon) - layout इसके अंदर बनता है", "The project boundary (polygon) - the layout is made inside it"],
  ["[data-dk=ward]", "वार्ड का polygon और उसकी आबादी - आबादी उसके manholes में बँटती है", "A ward polygon and its population - spread over its manholes"],
  ["[data-dk=spot]", "Spot level (GL) का बिंदु - manholes का GL इन बिंदुओं से (TIN)", "A spot level (GL) point - the manholes' GL comes from these points (TIN)"],
  ["[data-dk=stp]", "STP / outfall की जगह - Layout के बाद उसके सबसे पास का manhole बताया जाता है; उसे \"STP manhole\" में लिखें", "The STP / outfall's place - after the layout its nearest manhole is told; write it in \"STP manhole\""],
  ["[data-dk=point]", "नाम वाला बिंदु (जैसे pumping station, भवन) - नक्शे पर पहचान के लिए", "A named point (e.g. a pumping station, a building) - to find it on the map"],
  ["#mklayout", "खींची सड़कों से sewer layout बनाएँ: manholes, sewers, GL, आबादी - साथ में layout की DXF और boundary की KML", "Make the sewer layout from the roads drawn: manholes, sewers, GL, population - with the layout's DXF and the boundary's KML"],
  // zoning and design
  ["#stp", "जिस manhole से sewage STP को जाता है - Layout के बाद STP बिंदु के पास का manhole layout के सार में लिखा आता है; खाली = कोई तय STP नहीं", "The manhole the sewage leaves for the STP - after the layout the manhole nearest the STP point is told in the layout's summary; empty = no fixed STP"],
  ["#catalog", "Pipe catalog: pipe का material, class और sizes", "Pipe catalog: the pipes' material, class and sizes"],
  ["#joint", "Pipes के joint का प्रकार: S/S या collar (जिस catalog में हो)", "The pipes' joint: S/S or collar (where the catalog has them)"],
  ["#popbase","आधार वर्ष की आबादी - उससे design वर्ष (+30) तक; खाली = layout के वार्डों की", "The base-year population - grown from it to the design year (+30); empty = the layout's wards'"],
  ["#baseyear", "आधार वर्ष (आज का / योजना शुरू होने का)", "The base year (today / the scheme's start)"],
  ["#lpcd", "प्रति व्यक्ति प्रति दिन sewage (लीटर); default 108", "Sewage per person per day (litres); default 108"],
  ["#startdepth", "शुरुआती manhole पर sewer की गहराई (m); default 0.7", "The sewer's depth at a starting manhole (m); default 0.7"],
  ["#stagebox > summary", "आधार वर्ष, +15 और +30 वर्ष की आबादी census से (stages)", "The population at the base year, +15 and +30 years from the census (stages)"],
  ["#census", "Census की आबादी: वर्ष आबादी, … (जैसे 2001 1374963, 2011 1636569)", "The census population: year population, … (e.g. 2001 1374963, 2011 1636569)"],
  ["#popmeth", "Census से आगे की आबादी किस तरीके से", "How the population is carried forward from the census"],
  ["#popfl", "Floating आबादी (बाहर से आने वाले) % - sewage में जुड़ती है; default 10", "Floating population (visitors) % - added to the sewage; default 10"],
  ["#zsetbox > summary", "Zoning कैसे बँटे: pumping, गहराई, manholes की दूरी, zones की संख्या", "How the zoning divides: pumping, depth, manhole spacing, number of zones"],
  ["#zmode", "स्वतंत्र: sewer बहुत गहरा हो तो अपने-आप pumping station; या केवल दिए outfalls / STP पर", "Free: a pumping station where the sewer gets too deep; or only the given outfalls / STP"],
  ["#maxdepth", "Sewer की अधिकतम गहराई (m) - इससे गहरे पर pumping; खाली = 10", "The sewer's largest depth (m) - deeper means pumping; empty = 10"],
  ["#bdrop", "मोड़ वाले manhole पर 30 mm का drop", "A 30 mm drop at a bend's manhole"],
  ["#mhsp", "दो manholes के बीच अधिकतम दूरी (m) - लंबे sewer में बीच के manholes; default 30", "The largest distance between two manholes (m) - manholes in between on a long sewer; default 30"],
  ["#bangle", "इतने अंश या उससे बड़े मोड़ पर manhole; default 20", "A manhole at a bend of this many degrees or more; default 20"],
  ["#maxz", "ज़मीन की ढलान से अधिकतम कितने zones; default 8", "The most zones from the ground slope; default 8"],
  ["#toolbox > summary", "नक्शे पर barrier, zone लूप और crossing रेखाएँ - zoning इन्हें मानती है", "Barrier, zone loop and crossing lines on the map - the zoning follows them"],
  ["[data-draw=barrier]", "Barrier रेखा: नदी, रेल, बड़ी सड़क - sewer इसे पार नहीं करता", "Barrier line: a river, railway, highway - no sewer crosses it"],
  ["[data-draw=loop]", "Zone लूप: इस घेरे के manholes एक ही zone में", "Zone loop: the manholes in this ring go into one zone"],
  ["[data-draw=crossing]", "Crossing रेखा: barrier को यहाँ पार किया जा सकता है", "Crossing line: the barrier may be crossed here"],
  ["#zrun", "Zoning options निकालें: ज़मीन की ढलान से zones, हर option की लागत, pumping stations", "Work out the zoning options: zones from the ground slope, each option's cost, pumping stations"],
  ["#options", "Zoning के options: एक चुनें - उसी का design होगा", "The zoning options: choose one - it is the one designed"],
  ["#zexport", "चुने option के zones: DXF + KML + Excel", "The chosen option's zones: DXF + KML + Excel"],
  ["#drun", "चुने option के हर sewer का व्यास, ढलान, गहराई; pumping stations, rising mains - और DPR", "Each sewer's diameter, slope, depth for the chosen option; pumping stations, rising mains - and the DPR"],
  ["#editbox > summary", "Design के नक्शे पर sewer / manhole click करके व्यास, ढलान, trunk, GL, invert बदलें; फिर Zoning और Design दोबारा", "Click a sewer / manhole on the design's map to change its diameter, slope, trunk, GL, invert; then the zoning and design again"],
  // outputs, table
  ["#outbox > summary", "Project की सब files एक जगह: बनाएँ, खोलें, folder में देखें", "Every file of the project in one place: make, open, show in its folder"],
  ["#outlist button[data-make]", "यह file बनाएँ / फिर बनाएँ (उसके चरण का अपना बटन)", "Make / make again this file (its step's own button)"],
  ["#outlist button[data-open]", "File उसके program (Excel, AutoCAD …) में खोलें", "Open the file in its program (Excel, AutoCAD …)"],
  ["#outlist button[data-folder]", "Explorer में folder खोलें", "Open the folder in Explorer"],
  ["#outre", "सूची फिर पढ़ें", "Read the list again"],
  ["#tblq", "नाम से पंक्तियाँ खोजें", "Find rows by name"],
  ["#tblfail", "केवल वे पंक्तियाँ जिनकी कोई जाँच पूरी नहीं होती", "Only the rows with a check not met"],
  ["#tblclear", "तालिका में किए सब बदलाव हटाएँ", "Clear every change made in the table"],
];

// the tour: sel = the element lit (sec: its whole section); passed over when not on the page / hidden
export const TOUR = [
  { sel: "#side header h1", hi: ["सीवर network design", "नक्शे या DXF से sewer network, zoning के options, हर sewer का design, pumping stations और DPR। यह tour 1 मिनट का है; \"छोड़ें\" या Esc से कभी भी बंद।"],
    en: ["Sewer network design", "From a map or a DXF to the sewer network, the zoning options, each sewer's design, pumping stations and the DPR. This tour takes a minute; \"Skip\" or Esc closes it any time."] },
  { sel: "#side .hbtns", hi: ["रंग, Simple / Advanced, भाषा", "◐ हल्का / गहरा रंग; Simple में सिर्फ़ ज़रूरी खाने (बाकी अपने default पर), Advanced में सब; हिंदी ↔ English।"],
    en: ["Colours, Simple / Advanced, language", "◐ light / dark; Simple shows the essential fields (the rest at their defaults), Advanced every one; Hindi ↔ English."] },
  { sel: "#pname", sec: true, hi: ["1. Project", "नाम लिखें, या सहेजा project खोलें; Google Earth की KML / KMZ से सड़कें, वार्ड, spot levels, STP।"], en: ["1. Project", "Type a name, or open a saved project; roads, wards, spot levels, the STP from a Google Earth KML / KMZ."] },
  { sel: "#dxffile", sec: true, hi: ["2. DXF drawing", "मौजूदा sewer network की AutoCAD drawing: layers चुनें, network निकालें, फिर उसकी जाँच और सुधार यहीं।"], en: ["2. DXF drawing", "An AutoCAD drawing of an existing sewer network: choose its layers, read the network, then check and correct it here."] },
  { sel: "#mklayout", sec: true, hi: ["3. Layout", "नक्शे पर सड़कें, boundary, वार्ड (आबादी), spot levels, STP खींचें - फिर \"Layout बनाएँ\": manholes और sewers।"], en: ["3. Layout", "Draw roads, the boundary, wards (population), spot levels, the STP on the map - then \"Make layout\": manholes and sewers."] },
  { sel: "#stp", hi: ["4. Zoning और design के inputs", "STP manhole, pipe catalog, आबादी और आधार वर्ष; Advanced में sewage, गहराई, stages और zoning की सेटिंग।"], en: ["4. Zoning and design inputs", "The STP manhole, pipe catalog, population and base year; sewage, depth, stages and zoning settings in Advanced."] },
  { sel: "#toolbox", hi: ["5. नक्शे पर औज़ार", "Barrier, zone लूप, crossing - zoning इन्हें मानती है।"], en: ["5. Tools on the map", "Barriers, zone loops, crossings - the zoning follows them."] },
  { sel: "#zrun", hi: ["6. Zoning options", "ज़मीन की ढलान से zones के कई options और उनकी लागत; एक चुनें।"], en: ["6. Zoning options", "Several zone options from the ground slope and their costs; choose one."] },
  { sel: "#drun", hi: ["7. Design", "चुने option के हर sewer का व्यास, ढलान, गहराई; pumping stations, rising mains, DPR; फिर तालिका और बदलाव।"], en: ["7. Design", "Each sewer's diameter, slope, depth for the chosen option; pumping stations, rising mains, the DPR; then the table and changes."] },
  { sel: "#outbox", hi: ["Outputs", "सब files एक जगह: बनाएँ, खोलें, folder में देखें।"], en: ["Outputs", "Every file in one place: make, open, show in its folder."] },
  { sel: "#map", hi: ["नक्शा", "ऊपर बाएँ नाम से खोज (Ctrl+F); दाएँ परतें और 🌐 URL से अपना नक्शा।"], en: ["The map", "Find by name at the top left (Ctrl+F); the layers and 🌐 your own map by URL at the right."] },
  { sel: "#guidebtn", hi: ["मदद", "? = पूरी मार्गदर्शिका (हर चरण, हर खाना); ▶ = यह tour फिर। हर बटन पर mouse रखें तो उसका काम दिखता है।"],
    en: ["Help", "? = the full guide (every step, every field); ▶ = this tour again. Hold the mouse over any button to see what it does."] },
];

const T = (hi, en) => [hi, en];
// the guide: chapters of steps and fields ("name — what it is / why, its default")
export const GUIDE = {
  title: T("सीवर network design - मार्गदर्शिका", "Sewer network design - the guide"),
  sub: T("नक्शे या DXF से sewer network, zoning के options, हर sewer का design, pumping stations और DPR - चरण-दर-चरण।",
    "From a map or a DXF to the sewer network, the zoning options, each sewer's design, pumping stations and the DPR - step by step."),
  chapters: [
    { title: T("शुरू करने से पहले", "Before you start"), steps: [
      T("App एक design सहायक है: हर नतीजा tender / निर्माण से पहले योग्य engineer से जँचवाएँ।", "The app is a design aid: have a qualified engineer check every result before tender / construction."),
      T("काम का क्रम बाएँ panel में ऊपर से नीचे है: Project → DXF या Layout → inputs → औज़ार → Zoning options → Design → Outputs।", "The order of work is the left panel's, top to bottom: Project → DXF or Layout → inputs → Tools → Zoning options → Design → Outputs."),
      T("Simple में सिर्फ़ ज़रूरी खाने दिखते हैं; छिपे खाने अपने default पर चलते हैं। Advanced में सब।", "Simple shows the essential fields; the hidden ones run at their defaults. Advanced shows every one."),
      T("ज़रूरी चीज़ें: सड़कों का नक्शा (KML / KMZ) या sewer network की DXF; ज़मीन के level (spot levels या DXF के GL); वार्ड-वार आबादी या census; STP / outfall की जगह।", "What you need: a road map (KML / KMZ) or a DXF of the sewer network; ground levels (spot levels or the DXF's GLs); ward-wise population or the census; the STP / outfall's place."),
      T("हर बटन / खाने पर mouse रखें - उसका काम दिखता है।", "Hold the mouse over any button / field - it tells what it does."),
    ] },
    { title: T("1. Project", "1. Project"), steps: [
      T("\"नाम\" में project का नाम लिखें; पहले का project सूची से चुनकर \"खोलें\"।", "Type the project's name in \"Name\"; an earlier project: pick it from the list and \"Open\"."),
      T("Google Earth में बना नक्शा: \"KML / KMZ file खोलें\" - सड़कें, boundary, वार्ड + आबादी, spot levels, STP आ जाते हैं।", "A map made in Google Earth: \"Open a KML / KMZ file\" - roads, boundary, wards + population, spot levels, the STP come in."),
    ] },
    { title: T("2. DXF drawing (मौजूदा network)", "2. DXF drawing (an existing network)"), steps: [
      T("\"DXF file चुनें\", EPSG (UTM zone) चुनें; layers की तालिका में sewer, manhole और GL की layers पर टिक।", "\"Pick a DXF file\", choose the EPSG (UTM zone); tick the sewer, manhole and GL layers in the layer table."),
      T("\"Network निकालें\": manholes, sewers, नाम, GL। नीचे गड़बड़ियों की सूची - click से नक्शे पर।", "\"Read the network\": manholes, sewers, names, GL. The problems are listed below - a click shows one on the map."),
      T("\"अपने-आप सुधार\" छोटे gaps, T-joints और loops ठीक करता है; बाकी हाथ से: खिसकाएँ, जोड़ें, मिलाएँ, तोड़ें। हर बदलाव Undo से वापस।", "\"Repair\" mends small gaps, T-joints and loops; the rest by hand: move, connect, merge, split. Undo takes back every change."),
      T("GL न हो तो \"Label से GL\" या \"सुझाव लगाएँ\"। Outfall manhole \"चुनें\" से manhole पर click करके।", "No GL: \"GL from labels\" or \"Apply suggestions\". The outfall manhole: \"Select\" and click the manhole."),
    ], fields: [
      T("Prefix — drawing में नाम न हो तो बने नाम: MH-1, CO-1 …", "Prefix — the names made where the drawing gives none: MH-1, CO-1 …"),
    ] },
    { title: T("3. Layout (नक्शे से network)", "3. Layout (a network from the map)"), steps: [
      T("नक्शे पर सड़कें खींचें (हर click एक बिंदु, Enter से पूरा), project boundary, वार्ड + आबादी, कम से कम 3 spot levels, STP।", "Draw the roads on the map (a point per click, Enter to finish), the project boundary, wards + population, at least 3 spot levels, the STP."),
      T("\"Layout बनाएँ\": सड़कों पर manholes और sewers, हर manhole का GL और आबादी; साथ में layout की DXF और boundary की KML (Outputs में)।", "\"Make layout\": manholes and sewers along the roads, each manhole's GL and population; with the layout's DXF and the boundary's KML (in Outputs)."),
      T("\"⇩ KML download\" से अपनी drawing सहेजें - बाद में \"KML / KMZ file खोलें\" से वापस।", "\"⇩ KML download\" keeps your drawing - open it again later with \"Open a KML / KMZ file\"."),
    ], fields: [
      T("GL — spot levels से (TIN) या एक ही मान (केवल मोटा अनुमान)", "GL — from spot levels (TIN) or one value (a rough guess only)"),
      T("Manhole दूरी — लंबी सड़क पर इतने m पर manhole; default 30", "Manhole spacing — a manhole every so many m on a long road; default 30"),
    ] },
    { title: T("4. Zoning और design के inputs", "4. Zoning and design inputs"), steps: [
      T("STP manhole (Layout के बाद STP बिंदु के पास का manhole layout के सार में लिखा आता है), pipe catalog, आधार वर्ष और उसकी आबादी (खाली = वार्डों की)।", "The STP manhole (after the layout the manhole nearest the STP point is told in the layout's summary), the pipe catalog, the base year and its population (empty = the wards')."),
      T("Advanced: sewage lpcd, शुरुआती गहराई, census से stages, और zoning की सेटिंग।", "Advanced: sewage lpcd, start depth, stages from the census, and the zoning settings."),
    ], fields: [
      T("Sewage (lpcd) — प्रति व्यक्ति प्रति दिन; default 108", "Sewage (lpcd) — per person per day; default 108"),
      T("शुरुआती गहराई — शुरुआती manhole पर (m); default 0.7", "Start depth — at a starting manhole (m); default 0.7"),
      T("Floating आबादी % — default 10", "Floating population % — default 10"),
      T("अधिकतम गहराई — इससे गहरे पर pumping station; खाली = 10 m", "Maximum depth — deeper means a pumping station; empty = 10 m"),
      T("Manholes की अधिकतम दूरी — default 30 m; मोड़ पर manhole — 20° या अधिक", "Largest manhole spacing — default 30 m; a manhole at a bend — 20° or more"),
      T("अधिकतम zones — ज़मीन की ढलान से; default 8", "Most zones — from the ground slope; default 8"),
    ] },
    { title: T("5. नक्शे पर औज़ार", "5. Tools on the map"), steps: [
      T("Barrier रेखा (नदी, रेल) को sewer पार नहीं करता; crossing वहाँ पार करने देती है; zone लूप अपने manholes एक zone में रखता है।", "No sewer crosses a barrier line (river, railway); a crossing lets it pass there; a zone loop keeps its manholes in one zone."),
    ] },
    { title: T("6. Zoning options और 7. Design", "6. Zoning options and 7. Design"), steps: [
      T("\"Zoning options निकालें\": ज़मीन की ढलान से कई options, हर एक की लागत और pumping stations - एक चुनें।", "\"Zoning options\": several options from the ground slope, each one's cost and pumping stations - choose one."),
      T("\"चुने option के zones\" से उसके zones की DXF + KML + Excel।", "\"The chosen option's zones\" gives its zones as DXF + KML + Excel."),
      T("\"चुने option का design\": हर sewer का व्यास, ढलान, गहराई; pumping stations, rising mains; report, plan, L-section और DPR बनते हैं।", "\"Design the chosen option\": each sewer's diameter, slope, depth; pumping stations, rising mains; the report, plan, L-section and DPR are written."),
      T("\"☷ Sewer / manhole तालिका\": हर sewer / manhole, जाँच, खोज, बदलाव (व्यास, ढलान, trunk, GL, invert), CSV - फिर Design दोबारा।", "\"☷ Sewer / manhole table\": every sewer / manhole, checks, find, changes (diameter, slope, trunk, GL, invert), CSV - then the design again."),
    ] },
    { title: T("Outputs और नक्शा", "Outputs and the map"), steps: [
      T("Outputs: हर file का अपना खाना - बनाएँ / फिर बनाएँ, खोलें, 📁 folder में।", "Outputs: each file has its card - make / make again, open, 📁 in its folder."),
      T("नक्शे पर ऊपर बाएँ नाम से खोज (Ctrl+F); दाएँ परतें; 🌐 URL से अपना नक्शा (XYZ / WMS)।", "On the map: find by name at the top left (Ctrl+F); the layers at the right; 🌐 your own map by URL (XYZ / WMS)."),
    ] },
    { title: T("कुछ गड़बड़ हो तो", "When something goes wrong"), steps: [
      T("बटन बंद है: उससे पहले का चरण बाकी - पहले Layout / network, फिर Zoning, फिर Design।", "A button is off: a step before it is left - first the layout / network, then the zoning, then the design."),
      T("Sewer बहुत गहरे: अधिकतम गहराई घटाएँ (अधिक pumping stations) या STP / outfall बदलें।", "Sewers too deep: lower the maximum depth (more pumping stations) or change the STP / outfall."),
      T("DXF network के टुकड़े: \"अपने-आप सुधार\", फिर गड़बड़ियों की सूची से एक-एक।", "A DXF network in pieces: \"Repair\", then the problems list one by one."),
      T("Excel / AutoCAD नहीं खुला: Outputs में 📁 से folder खोलकर file हाथ से खोलें।", "Excel / AutoCAD did not open: open the folder with 📁 in Outputs and the file by hand."),
    ] },
  ],
};
