// Translate only fixed interface copy. Keep form values and farm data intact.
(() => {
  const root = document.documentElement;
  const storageKey = "kultiva.preferences";
  let saved;
  try { saved = JSON.parse(localStorage.getItem(storageKey)); } catch {}
  const prefs = {
    language: ["hi", "te"].includes(saved?.language) ? saved.language : "en",
    theme: ["light", "dark"].includes(saved?.theme) ? saved.theme : "system",
    layout: "auto"
  };
  const system = matchMedia("(prefers-color-scheme: dark)");
  function appearance() {
    root.lang = prefs.language;
    root.dataset.mode = prefs.theme === "system" ? (system.matches ? "dark" : "light") : prefs.theme;
    root.dataset.layout = prefs.layout;
    document.querySelector('meta[name="viewport"]').content = prefs.layout === "desktop"
      ? "width=1200" : "width=device-width, initial-scale=1";
  }
  appearance();
  system.addEventListener("change", appearance);

  const copy = `Toggle navigation|मेन्यू खोलें या बंद करें|మెనూ తెరవండి లేదా మూసివేయండి
Open workspace|कार्यक्षेत्र खोलें|కార్యస్థలం తెరవండి
No farmers assigned|कोई किसान नहीं जोड़ा गया|రైతులను కేటాయించలేదు
Loading estimate…|अनुमान लोड हो रहा है…|అంచనా వస్తోంది…
Checking your session…|खाता जाँच रहे हैं…|ఖాతాను పరిశీలిస్తున్నాం…
Enter your details to calculate|गणना के लिए विवरण भरें|లెక్కించడానికి వివరాలు ఇవ్వండి
An account with this email already exists|इस ईमेल का खाता पहले से है|ఈ ఇమెయిల్‌తో ఖాతా ఉంది
Farmer is already assigned to this farm|किसान इस खेत से पहले से जुड़ा है|రైతు ఇప్పటికే ఈ పొలానికి కేటాయించబడ్డారు
Current password is incorrect|मौजूदा पासवर्ड गलत है|ప్రస్తుత పాస్‌వర్డ్ తప్పు
Password must contain between 12 and 128 characters.|पासवर्ड में 12 से 128 वर्ण रखें।|పాస్‌వర్డ్‌లో 12 నుండి 128 అక్షరాలు ఉండాలి.
Password must contain at least one letter and one number.|पासवर्ड में कम से कम एक अक्षर और एक अंक रखें।|పాస్‌వర్డ్‌లో కనీసం ఒక అక్షరం, ఒక అంకె ఉండాలి.
Simulation results unavailable.|सिमुलेशन परिणाम उपलब्ध नहीं हैं।|నమూనా ఫలితాలు అందుబాటులో లేవు.
simulated farm-seasons|कृषि मौसम के सिमुलेशन|నమూనా పంట కాలాలు
mm mean seasonal irrigation|मिमी औसत मौसमी सिंचाई|మి.మీ. సగటు కాలానుగుణ నీటిపారుదల
mean relative yield|औसत सापेक्ष उपज|సగటు సాపేక్ష దిగుబడి
Account access|खाता सहायता|ఖాతా సహాయం
Choose an action|विकल्प चुनें|ఎంపికను ఎంచుకోండి
Reset password|पासवर्ड रीसेट करें|పాస్‌వర్డ్ మార్చండి
Resend verification email|पुष्टि ईमेल फिर भेजें|ధృవీకరణ ఇమెయిల్ మళ్లీ పంపండి
Verify email|ईमेल की पुष्टि करें|ఇమెయిల్ ధృవీకరించండి
Enter your signup password|खाता बनाते समय चुना पासवर्ड डालें|నమోదు చేసినప్పుడు ఇచ్చిన పాస్‌వర్డ్ నమోదు చేయండి
Send email|ईमेल भेजें|ఇమెయిల్ పంపండి
Request a new email|नया ईमेल मँगाएँ|కొత్త ఇమెయిల్ కోరండి
Working…|कृपया प्रतीक्षा करें…|దయచేసి వేచి ఉండండి…
Farmer created. Farmer ID|किसान जोड़ा गया। किसान आईडी|రైతును చేర్చారు. రైతు ఐడీ
Email delivery is unavailable. Contact your administrator.|ईमेल सेवा उपलब्ध नहीं है। प्रशासक से संपर्क करें।|ఇమెయిల్ సేవ అందుబాటులో లేదు. నిర్వాహకులను సంప్రదించండి.
Check your email to verify your account before signing in.|साइन इन से पहले ईमेल खोलकर खाते की पुष्टि करें।|సైన్ ఇన్ ముందు ఇమెయిల్ ద్వారా ఖాతా ధృవీకరించండి.
Verify your email before signing in. You can request another link.|साइन इन से पहले ईमेल की पुष्टि करें। नया लिंक मँगा सकते हैं।|సైన్ ఇన్ ముందు ఇమెయిల్ ధృవీకరించండి. కొత్త లింక్ కోరవచ్చు.
If eligible, you will receive an email. Check your inbox and spam folder.|यदि खाता पात्र है तो ईमेल मिलेगा। इनबॉक्स और स्पैम देखें।|అర్హత ఉంటే ఇమెయిల్ వస్తుంది. ఇన్‌బాక్స్, స్పామ్ చూడండి.
Invalid or expired link. Request a new email.|लिंक अमान्य है या अवधि समाप्त हो गई है। नया ईमेल मँगाएँ।|లింక్ చెల్లదు లేదా గడువు ముగిసింది. కొత్త ఇమెయిల్ కోరండి.
Email verified. Sign in to continue.|ईमेल की पुष्टि हुई। साइन इन करें।|ఇమెయిల్ ధృవీకరించారు. సైన్ ఇన్ చేయండి.
Check your details and try again.|विवरण जाँचकर फिर प्रयास करें।|వివరాలు చూసి మళ్లీ ప్రయత్నించండి.
Connection failed. Please retry.|कनेक्शन विफल। फिर प्रयास करें।|కనెక్షన్ విఫలమైంది. మళ్లీ ప్రయత్నించండి.
Confirm your Cultinex password to link Google.|Google जोड़ने के लिए अपना Cultinex पासवर्ड डालें।|Google లింక్ చేయడానికి మీ Cultinex పాస్‌వర్డ్ నమోదు చేయండి.
Cultinex password|Cultinex पासवर्ड|Cultinex పాస్‌వర్డ్
Link Google and sign in|Google जोड़ें और साइन इन करें|Google లింక్ చేసి సైన్ ఇన్ చేయండి
Continue with Google (Gmail)|Google (Gmail) से जारी रखें|Google (Gmail) తో కొనసాగండి
Email verification code|ईमेल सत्यापन कोड|ఇమెయిల్ ధృవీకరణ కోడ్
Check your inbox and spam folder. Your code expires in 10 minutes.|अपना इनबॉक्स और स्पैम फ़ोल्डर देखें। कोड 10 मिनट तक मान्य है।|ఇన్‌బాక్స్, స్పామ్ ఫోల్డర్ చూడండి. కోడ్ 10 నిమిషాల వరకు చెల్లుతుంది.
Wait one minute before requesting a new code.|नया कोड माँगने से पहले एक मिनट रुकें।|కొత్త కోడ్ కోసం ఒక నిమిషం వేచి ఉండండి.
Check your code and password or request a new code.|कोड और पासवर्ड जाँचें या नया कोड माँगें।|కోడ్, పాస్‌వర్డ్ తనిఖీ చేయండి లేదా కొత్త కోడ్ కోరండి.
or|या|లేదా
Phone number|फ़ोन नंबर|ఫోన్ నంబర్
Send code|कोड भेजें|కోడ్ పంపండి
SMS code|SMS कोड|SMS కోడ్
Verify and continue|सत्यापित करें और आगे बढ़ें|ధృవీకరించి కొనసాగండి
Change number or resend|नंबर बदलें या फिर से भेजें|నంబర్ మార్చండి లేదా మళ్లీ పంపండి
Include your country code. Google processes your number for verification and spam prevention. SMS charges may apply.|देश कोड जोड़ें। Google सत्यापन और स्पैम रोकने के लिए नंबर का उपयोग करता है। SMS शुल्क लग सकता है।|దేశ కోడ్ చేర్చండి. ధృవీకరణ, స్పామ్ నివారణ కోసం Google మీ నంబర్‌ను ఉపయోగిస్తుంది. SMS ఛార్జీలు వర్తించవచ్చు.
Google and phone are unavailable. Please use email.|Google और फ़ोन उपलब्ध नहीं हैं। ईमेल का उपयोग करें।|Google మరియు ఫోన్ అందుబాటులో లేవు. ఈమెయిల్ వాడండి.
Previous|पिछला|మునుపటి
Next|अगला|తదుపరి
Change password|पासवर्ड बदलें|పాస్‌వర్డ్ మార్చండి
Current password|वर्तमान पासवर्ड|ప్రస్తుత పాస్‌వర్డ్
New password|नया पासवर्ड|కొత్త పాస్‌వర్డ్
Save and sign out everywhere|सहेजें और सभी जगह से साइन आउट करें|భద్రపరిచి అన్ని చోట్ల సైన్ అవుట్ చేయండి
Password changed. Sign in again.|पासवर्ड बदल गया। फिर से साइन इन करें।|పాస్‌వర్డ్ మారింది. మళ్లీ సైన్ ఇన్ చేయండి.
View demo →|डेमो देखें →|డెమో చూడండి →
View demo|डेमो देखें|డెమో చూడండి
Show|दिखाएँ|చూపించు
Hide|छिपाएँ|దాచు
12+ characters|12 या अधिक अक्षर|కనీసం 12 అక్షరాలు
One letter|एक अक्षर|ఒక అక్షరం
One number|एक अंक|ఒక అంకె
Good afternoon|नमस्कार|శుభ మధ్యాహ్నం
Good evening|शुभ संध्या|శుభ సాయంత్రం
Field overview|खेत का विवरण|పొలం వివరాలు
28 °C · 34% soil moisture|28 °C · मिट्टी में 34% नमी|28 °C · నేలలో 34% తేమ
Area unit|क्षेत्रफल की इकाई|విస్తీర్ణం ప్రమాణం
Acres|एकड़|ఎకరాలు
Square yards / Gajas|वर्ग गज|చదరపు గజాలు
Guntas|गुंटे|గుంటలు
Square feet / Chadarapu adugu|वर्ग फुट|చదరపు అడుగులు
Cents|सेंट|సెంట్లు
I want a farmer to be able to open Cultinex and answer a simple question: which part of my field needs water today?|मैं चाहता हूँ कि किसान Cultinex खोलकर इस सवाल का जवाब पा सके: आज मेरे खेत के किस हिस्से को पानी चाहिए?|రైతు Cultinex తెరిచి ఒక ప్రశ్నకు సమాధానం పొందాలని కోరుకుంటాను: ఈ రోజు నా పొలంలో ఏ భాగానికి నీరు అవసరం?
Pricing calculator|मूल्य कैलकुलेटर|ధర కాలిక్యులేటర్
Hectares|हेक्टेयर|హెక్టార్లు
Farm area|खेत का क्षेत्रफल|పొలం విస్తీర్ణం
Retry pricing|कीमत फिर देखें|ధర మళ్లీ చూడండి
Rates unavailable|दरें उपलब्ध नहीं हैं|ధరలు అందుబాటులో లేవు
How Cultinex works|Cultinex कैसे काम करता है|Cultinex ఎలా పనిచేస్తుంది
Connect your farm|अपना खेत जोड़ें|మీ పొలాన్ని జోడించండి
Create an account. Your administrator assigns your farms.|खाता बनाएँ। प्रशासक आपके खेत जोड़ेंगे।|ఖాతా తెరవండి. నిర్వాహకులు మీ పొలాలను జోడిస్తారు.
Plan your day|दिन की योजना बनाएँ|రోజు ప్రణాళిక
Use the estimates to plan your work. You control irrigation.|अनुमान से काम की योजना बनाएँ। सिंचाई आपके नियंत्रण में है।|అంచనాలతో పని ప్లాన్ చేయండి. నీటిపారుదల మీ నియంత్రణలో ఉంటుంది.
Where can I see my assigned farms?|मुझे सौंपे गए खेत कहाँ दिखेंगे?|నాకు కేటాయించిన పొలాలను ఎక్కడ చూడగలను?
Sign in and open your workspace. If your farm is missing, ask your administrator to check its assignment.|साइन इन करके अपना वर्कस्पेस खोलें। अगर आपका खेत नहीं दिखता है, तो अपने व्यवस्थापक से जाँच करने को कहें।|సైన్ ఇన్ చేసి మీ వర్క్‌స్పేస్ తెరవండి. మీ పొలం కనిపించకపోతే, కేటాయింపును పరిశీలించమని మీ నిర్వాహకుడిని అడగండి.
How do I reset my password?|मैं अपना पासवर्ड कैसे रीसेट करूँ?|నా పాస్‌వర్డ్‌ను ఎలా రీసెట్ చేయాలి?
Open Sign in and select Forgot your password to start recovery.|साइन इन पेज खोलें और पासवर्ड भूल गए विकल्प चुनें।|సైన్ ఇన్ పేజీ తెరిచి పాస్‌వర్డ్ మర్చిపోయారా అనే ఎంపికను ఎంచుకోండి.
What can I compare before irrigating?|सिंचाई से पहले मैं किसकी तुलना कर सकता हूँ?|నీరు పెట్టే ముందు వేటిని పోల్చవచ్చు?
Review water estimates by zone to help plan irrigation and pumping costs.|सिंचाई और पंपिंग की लागत की योजना बनाने के लिए हर क्षेत्र के पानी के अनुमान देखें।|నీటిపారుదల, పంపింగ్ ఖర్చులను అంచనా వేయడానికి ప్రతి జోన్‌కు అవసరమైన నీటి అంచనాలను చూడండి.
FAQs|आम सवाल|సాధారణ ప్రశ్నలు
How do I connect a farm?|खेत कैसे जोड़ें?|పొలాన్ని ఎలా జోడించాలి?
Does Cultinex control irrigation?|क्या Cultinex सिंचाई नियंत्रित करता है?|Cultinex నీటిపారుదలను నియంత్రిస్తుందా?
How are my details used?|मेरी जानकारी का उपयोग कैसे होता है?|నా వివరాలను ఎలా ఉపయోగిస్తారు?
Contact|संपर्क|సంప్రదించండి
Farms|खेत|పొలాలు
Locations|स्थान|ప్రాంతాలు
Last updated|अंतिम अपडेट|చివరి మార్పు
Manage|प्रबंधन|నిర్వహణ
Inquiries|पूछताछ|విచారణలు
Search farms|खेत खोजें|పొలాలు వెతకండి
Name or location|नाम या स्थान|పేరు లేదా ప్రాంతం
Sort|क्रम|క్రమం
Farmer|किसान|రైతు
Select a farmer|किसान चुनें|రైతును ఎంచుకోండి
No matching farms|कोई खेत नहीं मिला|పొలాలు కనబడలేదు
Connect your first farm|अपना पहला खेत जोड़ें|మీ మొదటి పొలాన్ని జోడించండి
Explore demo farm|डेमो खेत देखें|నమూనా పొలం చూడండి
Give your administrator the email or phone number you used to sign up. Once they assign your farm, select Refresh below.|प्रशासक को अपना पंजीकृत ईमेल या फ़ोन नंबर दें। खेत जुड़ने पर रीफ़्रेश करें।|మీ ఈమెయిల్ లేదా ఫోన్ నంబర్ నిర్వాహకులకు ఇవ్వండి. పొలం జోడించిన తర్వాత రిఫ్రెష్ చేయండి.
Staff sign-in|स्टाफ़ साइन इन|సిబ్బంది సైన్ ఇన్
My profile|मेरी प्रोफ़ाइल|నా ప్రొఫైల్
Save profile|प्रोफ़ाइल सहेजें|ప్రొఫైల్ సేవ్ చేయండి
Profile saved.|प्रोफ़ाइल सहेजी गई।|ప్రొఫైల్ సేవ్ అయింది.
My subscription|मेरी सदस्यता|నా సభ్యత్వం
Preferred plan|पसंदीदा योजना|ఇష్టమైన ప్లాన్
No plan selected|कोई योजना नहीं चुनी|ప్లాన్ ఎంచుకోలేదు
Save preference|पसंद सहेजें|ఎంపికను సేవ్ చేయండి
Preference saved.|पसंद सहेजी गई।|ఎంపిక సేవ్ అయింది.
Saving a preference does not start billing or operate equipment.|पसंद सहेजने से कोई शुल्क नहीं लगेगा और उपकरण चालू नहीं होंगे।|ఎంపికను సేవ్ చేస్తే చెల్లింపు జరగదు, పరికరాలు పని చేయవు.
Crop|फसल|పంట
Save crop|फसल सहेजें|పంటను సేవ్ చేయండి
Crop saved.|फसल सहेजी गई।|పంట సేవ్ అయింది.
Farmer accounts and assignments|किसान खाते और खेत आवंटन|రైతు ఖాతాలు, పొలం కేటాయింపులు
Disable account|खाता निष्क्रिय करें|ఖాతాను నిలిపివేయండి
Enable account|खाता सक्रिय करें|ఖాతాను ప్రారంభించండి
Remove assignment|आवंटन हटाएँ|కేటాయింపు తొలగించండి
Recent activity|हाल की गतिविधि|ఇటీవలి కార్యకలాపాలు
Open developer console|डेवलपर कंसोल खोलें|డెవలపర్ కన్సోల్ తెరవండి
Developer console|डेवलपर कंसोल|డెవలపర్ కన్సోల్
System health|सिस्टम की स्थिति|సిస్టమ్ స్థితి
Maintenance mode|रखरखाव मोड|నిర్వహణ మోడ్
Platform controls|प्लैटफ़ॉर्म नियंत्रण|ప్లాట్‌ఫామ్ నియంత్రణలు
New registrations|नए पंजीकरण|కొత్త నమోదులు
Accept pricing inquiries|मूल्य संबंधी पूछताछ स्वीकार करें|ధరల విచారణలను అనుమతించండి
Irrigation recommendations|सिंचाई के सुझाव|నీటిపారుదల సూచనలు
Accepted model version|स्वीकृत मॉडल संस्करण|ఆమోదించిన మోడల్ వెర్షన్
Review changes|बदलाव जाँचें|మార్పులు చూడండి
Confirm change|बदलाव की पुष्टि करें|మార్పును నిర్ధారించండి
Changes saved.|बदलाव सहेजे गए।|మార్పులు సేవ్ అయ్యాయి.
Audit log|ऑडिट लॉग|ఆడిట్ లాగ్
Farm access|खेत की अनुमति|పొలం యాక్సెస్
Use your Cultinex password and staff sign-in code.|Cultinex पासवर्ड और स्टाफ़ कोड का उपयोग करें।|Cultinex పాస్‌వర్డ్, సిబ్బంది కోడ్ ఉపయోగించండి.
Forgot your password?|पासवर्ड भूल गए?|పాస్‌వర్డ్ మర్చిపోయారా?
Contact your farm administrator for help accessing your account. Never share your password or verification codes.|अपने प्रशासक से सहायता लें। पासवर्ड या सत्यापन कोड साझा न करें।|నిర్వాహకులను సంప్రదించండి. పాస్‌వర్డ్ లేదా కోడ్‌లు పంచుకోవద్దు.
After you sign in, your administrator can connect your farm using your email.|साइन इन के बाद प्रशासक आपके ईमेल से खेत जोड़ सकते हैं।|సైన్ ఇన్ తర్వాత మీ ఈమెయిల్‌తో నిర్వాహకులు పొలం జోడించవచ్చు.
Select View latest to load inquiries.|पूछताछ के लिए नवीनतम देखें चुनें।|విచారణల కోసం తాజావి చూడండి ఎంచుకోండి.
ACCOUNT SECURITY|खाता सुरक्षा|ఖాతా భద్రత
Set up two-step sign-in|दो चरणों वाला साइन इन सेट करें|రెండు దశల సైన్ ఇన్ ఏర్పాటు
Add a time-based account to your authenticator app using this private key.|इस गुप्त कुंजी से अपने ऑथेंटिकेटर ऐप में समय आधारित खाता जोड़ें।|ఈ రహస్య కీతో మీ ప్రామాణీకరణ యాప్‌లో సమయ ఆధారిత ఖాతా జోడించండి.
Generate setup key|गुप्त कुंजी बनाएँ|రహస్య కీ సృష్టించండి
Six-digit code|छह अंकों का कोड|ఆరు అంకెల కోడ్
Verify and enable|पुष्टि करके चालू करें|నిర్ధారించి ప్రారంభించండి
Save your recovery codes|रिकवरी कोड सहेजें|రికవరీ కోడ్‌లు భద్రపరచండి
Store these somewhere private. Each code works once and this list appears only now.|इन्हें सुरक्षित जगह रखें। हर कोड एक बार काम करता है और सूची केवल अभी दिखेगी।|వీటిని సురక్షితంగా దాచండి. ప్రతి కోడ్ ఒక్కసారే పనిచేస్తుంది. జాబితా ఇప్పుడే కనిపిస్తుంది.
I saved them. Sign in again|सहेज लिए। फिर साइन इन करें|భద్రపరిచాను. మళ్లీ సైన్ ఇన్ చేయండి
Initial password (include letters and digits)|प्रारंभिक पासवर्ड (अक्षर और अंक)|ప్రారంభ పాస్‌వర్డ్ (అక్షరాలు, అంకెలు)
Signed out.|साइन आउट हो गया।|సైన్ అవుట్ అయ్యారు.
Incorrect email or password|ईमेल या पासवर्ड गलत है|ఇమెయిల్ లేదా పాస్‌వర్డ్ తప్పు
Please sign in to continue.|जारी रखने के लिए साइन इन करें।|కొనసాగడానికి సైన్ ఇన్ చేయండి.
A valid staff MFA code is required|मान्य स्टाफ़ MFA कोड ज़रूरी है|సరైన సిబ్బంది MFA కోడ్ అవసరం
Invalid authenticator code|प्रमाणीकरण कोड गलत है|ప్రామాణీకరణ కోడ్ తప్పు
Unable to register this email. Try signing in.|यह ईमेल दर्ज नहीं हो सका। साइन इन करके देखें।|ఈ ఇమెయిల్ నమోదు కాలేదు. సైన్ ఇన్ ప్రయత్నించండి.
Password must contain at least one letter and one number.|पासवर्ड में कम से कम एक अक्षर और एक अंक रखें।|పాస్‌వర్డ్‌లో కనీసం ఒక అక్షరం, ఒక అంకె ఉండాలి.
No inquiries found.|कोई पूछताछ नहीं मिली।|విచారణలు లేవు.
Create your first farm below.|नीचे अपना पहला खेत जोड़ें।|కింద మీ మొదటి పొలం జోడించండి.
Farm created.|खेत जोड़ा गया।|పొలం జోడించారు.
Farmer assigned.|किसान जोड़ा गया।|రైతును కేటాయించారు.
Simulation only|केवल सिमुलेशन|నమూనా మాత్రమే
Model estimate|मॉडल का अनुमान|నమూనా అంచనా
Checking Cultinex Brain…|Cultinex Brain से जाँच जारी…|Cultinex Brain తనిఖీ జరుగుతోంది…
Estimate expired. Check again.|अनुमान की अवधि समाप्त। फिर जाँचें।|అంచనా గడువు ముగిసింది. మళ్లీ చూడండి.
Advisory only. No equipment commands sent.|केवल सुझाव। उपकरण को आदेश नहीं भेजे गए।|సూచన మాత్రమే. పరికరాలకు ఆదేశాలు పంపలేదు.
SIMULATED DATA|नमूना डेटा|నమూనా సమాచారం
PREVIEW ONLY|केवल पूर्वावलोकन|ముందస్తు వీక్షణ
Prototype notice|प्रारूप की सूचना|నమూనా గమనిక
FARM WORKSPACE|खेत कार्यक्षेत्र|పొలం కార్యస్థలం
Overview|अवलोकन|అవలోకనం
My fields|मेरे भूखंड|నా పొలాలు
Irrigation plans|सिंचाई योजनाएँ|నీటిపారుదల ప్రణాళికలు
My devices|मेरे उपकरण|నా పరికరాలు
Reports|रिपोर्ट|నివేదికలు
← Public website|← मुख्य वेबसाइट|← ప్రధాన వెబ్‌సైట్
Good morning|सुप्रभात|శుభోదయం
Here is an overview of your assigned farm workspace.|आपको सौंपे गए खेतों का सारांश।|మీకు కేటాయించిన పొలాల వివరాలు.
This screen uses illustrative sample data. No real farm, sensor or device data is connected.|यह नमूना है। खेत, सेंसर या उपकरण का वास्तविक डेटा जुड़ा नहीं है।|ఇది నమూనా. పొలం, సెన్సర్ లేదా పరికరం నుంచి వాస్తవ సమాచారం లేదు.
Assigned farms|सौंपे गए खेत|కేటాయించిన పొలాలు
Sample account|नमूना खाता|నమూనా ఖాతా
Fields|भूखंड|పొలాలు
Illustrative count|नमूना संख्या|నమూనా సంఖ్య
Sample plans|नमूना योजनाएँ|నమూనా ప్రణాళికలు
Assigned devices|सौंपे गए उपकरण|కేటాయించిన పరికరాలు
Simulated inventory|नमूना सूची|నమూనా జాబితా
Only farms assigned to the signed-in farmer should appear here.|यहाँ केवल साइन इन किए किसान के खेत दिखने चाहिए।|ఇక్కడ సైన్ ఇన్ చేసిన రైతుకు కేటాయించిన పొలాలే కనిపించాలి.
DEMO|नमूना|నమూనా
Sample|नमूना|నమూనా
3 fields · Sample location|3 भूखंड · नमूना स्थान|3 పొలాలు · నమూనా ప్రాంతం
Illustrative plan status|योजना की नमूना स्थिति|నమూనా ప్రణాళిక స్థితి
Draft|मसौदा|ముసాయిదా
Review|समीक्षा|సమీక్ష
Planned|प्रस्तावित|ప్రణాళికలో
No live connection|लाइव कनेक्शन नहीं|ప్రత్యక్ష అనుసంధానం లేదు
Simulated|नमूना|నమూనా
Device actions are intentionally not available in this prototype.|इस प्रारूप में उपकरण नियंत्रण उपलब्ध नहीं है।|ఈ నమూనాలో పరికరాల నియంత్రణ లేదు.
SIMULATION|सिमुलेशन|నమూనా
Research benchmark only. No recommendation for your farm.|केवल शोध के आँकड़े। आपके खेत के लिए सुझाव नहीं।|పరిశోధన గణాంకాలు మాత్రమే. మీ పొలానికి సూచన కాదు.
Recent reports|हाल की रिपोर्ट|ఇటీవలి నివేదికలు
Sample report entries|नमूना रिपोर्ट|నమూనా నివేదికలు
Weekly field summary|साप्ताहिक खेत सारांश|వారపు పొలం సారాంశం
Irrigation overview|सिंचाई सारांश|నీటిపారుదల సారాంశం
PLATFORM CONSOLE|प्रबंधन पटल|నిర్వహణ విభాగం
Platform overview|प्लैटफ़ॉर्म का अवलोकन|వేదిక వివరాలు
Farms & fields|खेत और भूखंड|పొలాలు, భూభాగాలు
Device fleet|उपकरण समूह|పరికరాలు
Farmer accounts|किसान खाते|రైతుల ఖాతాలు
Alerts & audit|सूचनाएँ और समीक्षा|హెచ్చరికలు, తనిఖీ
Illustrative platform-wide operational visibility.|प्लैटफ़ॉर्म की गतिविधियों का नमूना।|వేదిక కార్యకలాపాల నమూనా.
All values below are simulated. Administrator visibility does not grant robot-control or farmer-plan approval permissions.|सभी आँकड़े नमूने हैं। देखने से रोबोट नियंत्रण या योजना मंज़ूरी का अधिकार नहीं मिलता।|అన్నీ నమూనా వివరాలు. వీక్షణతో రోబో నియంత్రణ లేదా ప్రణాళిక అనుమతులు రావు.
Registered farms|पंजीकृत खेत|నమోదైన పొలాలు
Illustrative|उदाहरण|ఉదాహరణ
UGV devices|UGV उपकरण|UGV పరికరాలు
Not live fleet data|उपकरणों का नमूना डेटा|నమూనా పరికరాల సమాచారం
Open alerts|लंबित सूचनाएँ|పెండింగ్ హెచ్చరికలు
Example alerts|नमूना सूचनाएँ|నమూనా హెచ్చరికలు
Farm network|खेतों का नेटवर्क|పొలాల నెట్‌వర్క్
Platform-wide sample overview|नमूना अवलोकन|నమూనా అవలోకనం
Sample · 3 fields|नमूना · 3 भूखंड|నమూనా · 3 పొలాలు
Sample · 5 fields|नमूना · 5 भूखंड|నమూనా · 5 పొలాలు
Fleet status|उपकरणों की स्थिति|పరికరాల స్థితి
Simulated inventory only|केवल नमूना सूची|నమూనా జాబితా మాత్రమే
Unavailable|अनुपलब्ध|అందుబాటులో లేదు
Roadmap|आगामी योजना|భవిష్యత్ ప్రణాళిక
Example account summary|खातों का नमूना सारांश|ఖాతాల నమూనా సారాంశం
Active sample accounts|सक्रिय नमूना खाते|క్రియాశీల నమూనా ఖాతాలు
Pending sample invitations|लंबित नमूना निमंत्रण|పెండింగ్ నమూనా ఆహ్వానాలు
Account management and assignments require authenticated backend permissions.|खाते और आवंटन के लिए अनुमति आवश्यक है।|ఖాతాల నిర్వహణ, కేటాయింపులకు అనుమతి అవసరం.
Alerts & audit activity|सूचनाएँ और समीक्षा गतिविधि|హెచ్చరికలు, తనిఖీలు
Illustrative entries|नमूना प्रविष्टियाँ|నమూనా నమోదులు
Example: device heartbeat delayed|उदाहरण · उपकरण के संकेत में देरी|ఉదాహరణ · పరికర సంకేతం ఆలస్యం
Example: farm assignment updated|उदाहरण · खेत का आवंटन बदला|ఉదాహరణ · పొలం కేటాయింపు మారింది
Audit logging|ऑडिट रिकॉर्ड|తనిఖీ నమోదు
Not implemented|लागू नहीं|అమలు కాలేదు
Settings|सेटिंग्स|సెట్టింగ్‌లు
Language|भाषा|భాష
Appearance|रंग योजना|రంగుల అమరిక
System|डिवाइस के अनुसार|పరికరం ప్రకారం
Light|हल्का|లైట్
Dark|गहरा|డార్క్
Page layout|पेज का आकार|పేజీ అమరిక
Automatic|स्क्रीन के अनुसार|స్వయంచాలకం
Desktop|डेस्कटॉप|డెస్క్‌టాప్
Done|हो गया|పూర్తయింది
Why we built Cultinex|हमने Cultinex क्यों बनाया|Cultinex ఎందుకు రూపొందించాం
An extra round of spraying costs a farmer time and money. It also means another chance for exposure. We want farmers to have the information they need to decide when an extra trip into the field is worthwhile.|एक बार और छिड़काव करने में किसान का समय और पैसा लगता है। कीटनाशक के संपर्क में आने का एक और मौका भी बनता है। हम चाहते हैं कि किसानों के पास यह तय करने की जानकारी हो कि खेत में दोबारा जाना कब ज़रूरी है।|మరోసారి మందు పిచికారీ చేయడానికి రైతుకు సమయం, డబ్బు ఖర్చవుతాయి. మందుతో మళ్లీ సంపర్కం కలిగే అవకాశం కూడా ఉంటుంది. మరోసారి పొలానికి వెళ్లడం ఎప్పుడు అవసరమో నిర్ణయించుకునే సమాచారం రైతులకు అందాలన్నది మా లక్ష్యం.
Pesticides and health|कीटनाशक और स्वास्थ्य|పురుగుమందులు, ఆరోగ్యం
People who mix or spray pesticides face the greatest exposure. A splash on the skin or breathing in spray can cause poisoning at high enough doses. Others may encounter residues in food or water, usually at much lower levels. The risk depends on the chemical and the dose.|कीटनाशक मिलाने या छिड़कने वालों का संपर्क सबसे अधिक होता है। त्वचा या साँस के ज़रिए अधिक मात्रा शरीर में जाने से विषाक्तता हो सकती है। भोजन या पानी में अवशेषों से आम तौर पर बहुत कम संपर्क होता है। जोखिम रसायन और उसकी मात्रा पर निर्भर है।|పురుగుమందులు కలిపే లేదా పిచికారీ చేసే వారికే ఎక్కువగా మందు తగులుతుంది. చర్మం మీద పడి లేదా శ్వాస ద్వారా అధిక మోతాదులో శరీరంలోకి చేరితే విషప్రభావం కలగవచ్చు. ఆహారం లేదా నీటిలో అవశేషాల ద్వారా సాధారణంగా చాలా తక్కువ మోతాదు చేరుతుంది. ప్రమాదం రసాయనం, మోతాదుపై ఆధారపడుతుంది.
From soil to drinking water|मिट्टी से पीने के पानी तक|నేల నుంచి తాగునీటి వరకు
When crops cannot use all the nitrogen applied as fertilizer, farmers pay for nutrients they may lose. Rain or irrigation can carry nitrate down through the soil into wells. High nitrate levels in drinking water are especially dangerous for infants.|जब फसल उर्वरक की सारी नाइट्रोजन नहीं ले पाती तो किसान का पैसा भी बर्बाद हो सकता है। बारिश या सिंचाई का पानी नाइट्रेट को मिट्टी से कुओं तक पहुँचा सकता है। पीने के पानी में नाइट्रेट की अधिक मात्रा शिशुओं के लिए विशेष रूप से खतरनाक है।|ఎరువులోని నత్రజనిని పంట పూర్తిగా వాడుకోలేకపోతే రైతు ఖర్చు వృథా కావచ్చు. వర్షం లేదా సాగునీటితో నైట్రేట్ నేలలోకి ఇంకి బావులకు చేరవచ్చు. తాగునీటిలో అధిక నైట్రేట్ శిశువులకు ముఖ్యంగా ప్రమాదకరం.
Where we start|हमारी शुरुआत|మా తొలి అడుగు
Cultinex starts with water and cost. Farmers can review irrigation estimates by zone and plan their budget. Our longer-term goal is to help them avoid unnecessary applications while protecting their harvest and the water their families share.|हमने पानी और खर्च से शुरुआत की है। किसान हर हिस्से की सिंचाई का अनुमान देखकर बजट बना सकते हैं। हमारा लक्ष्य है कि किसान फसल और परिवार के पानी की रक्षा करते हुए अनावश्यक छिड़काव और उर्वरक से बच सकें।|నీరు, ఖర్చుతో మొదలుపెట్టాం. రైతులు ప్రాంతాల వారీగా సాగునీటి అంచనాలు చూసి బడ్జెట్ రూపొందించవచ్చు. పంటను, కుటుంబాలు వాడే నీటిని కాపాడుతూ అనవసరంగా మందులు, ఎరువులు వాడకుండా రైతులకు తోడ్పడటం మా దీర్ఘకాల లక్ష్యం.
Our team|हमारी टीम|మా బృందం
Our first question for every new feature is simple. What decision will it help a farmer make tomorrow morning?|हर नई सुविधा के लिए हमारा पहला सवाल है कि कल सुबह किसान को इससे कौन सा फैसला लेने में मदद मिलेगी?|ప్రతి కొత్త సదుపాయం గురించి మా మొదటి ప్రశ్న ఒక్కటే. రేపు ఉదయం రైతు ఏ నిర్ణయం తీసుకోవడానికి ఇది ఉపయోగపడుతుంది?
A farmer should be able to tell when a number is an estimate and when we simply lack enough information.|किसान को साफ़ दिखना चाहिए कि कोई संख्या अनुमान है या हमारे पास पर्याप्त जानकारी नहीं है।|ఏది అంచనో, ఎప్పుడు తగిన సమాచారం లేదో రైతుకు స్పష్టంగా తెలియాలి.
Every extra trip, bag of fertilizer and hour of pumping has a cost. Those costs belong in the plan before the money is spent.|हर अतिरिक्त चक्कर, खाद की बोरी और पंप चलाने के घंटे की कीमत है। खर्च से पहले इनका हिसाब योजना में होना चाहिए।|ప్రతి అదనపు ప్రయాణం, ఎరువుల బస్తా, పంపు నడిపే గంటకు ఖర్చు ఉంటుంది. ఖర్చు చేసే ముందే వాటిని ప్రణాళికలో చేర్చాలి.
We want interns to bring questions from the field back to the team, especially the ones a screen cannot answer.|हम चाहते हैं कि इंटर्न खेत से सवाल लेकर आएँ, खासकर वे जिनके जवाब स्क्रीन पर नहीं मिलते।|ఇంటర్న్‌లు పొలంలో ఎదురైన ప్రశ్నలను బృందం ముందుకు తీసుకురావాలి. ముఖ్యంగా తెరపై జవాబు దొరకని వాటిని.
A well can supply both a field and a family. That connection is why water quality matters to us as much as water use.|एक ही कुएँ से खेत और घर को पानी मिल सकता है। इसलिए पानी की गुणवत्ता हमारे लिए उसके इस्तेमाल जितनी ही अहम है।|ఒకే బావి పొలానికీ కుటుంబానికీ నీరు ఇస్తుంది. అందుకే నీటి వాడకం ఎంత ముఖ్యమో దాని నాణ్యత కూడా మాకు అంతే ముఖ్యం.
About Us|हमारे बारे में|మా గురించి
Chief Intern Officer|मुख्य इंटर्न अधिकारी|చీఫ్ ఇంటర్న్ ఆఫీసర్
Co-founder|सह-संस्थापक|సహ వ్యవస్థాపకుడు
Platform|प्लैटफ़ॉर्म|వేదిక
Pricing|कीमतें|ధరలు
Sign up|खाता बनाएँ|నమోదు
Sign in|साइन इन करें|సైన్ ఇన్
Sign out|साइन आउट|సైన్ అవుట్
Your farm,|आपका खेत,|మీ పొలం,
in one clear view.|एक नज़र में।|ఒకే చూపులో.
See your assigned farms, review irrigation estimates when available and plan your farm budget with Cultinex.|Cultinex में अपने खेत देखें, उपलब्ध सिंचाई अनुमानों की समीक्षा करें और खेती का बजट बनाएँ।|Cultinexలో మీ పొలాలను చూడండి, అందుబాటులో ఉన్న నీటిపారుదల అంచనాలను పరిశీలించి బడ్జెట్ రూపొందించండి.
Create an account|खाता बनाएँ|ఖాతా తెరవండి
Estimate pricing ↓|कीमत का अनुमान ↓|ధర అంచనా ↓
Explore the simulated farm preview ↗|खेत का नमूना देखें ↗|నమూనా పొలం చూడండి ↗
From field to decision.|खेत से फ़ैसले तक।|పొలం నుంచి నిర్ణయం వరకు.
Farm visibility|खेतों का विवरण|పొలాల వివరాలు
Organize farms, fields and operational information in a single workspace.|अपने खेत, भूखंड और काम का विवरण एक जगह रखें।|పొలాలు, భూభాగాలు, పనుల వివరాలు ఒకేచోట నిర్వహించండి.
Irrigation intelligence|सिंचाई की जानकारी|నీటిపారుదల సమాచారం
Review available estimates for each zone before you irrigate.|सिंचाई से पहले हर क्षेत्र के उपलब्ध अनुमान देखें।|నీరు పెట్టే ముందు ప్రతి ప్రాంతానికి అందుబాటులో ఉన్న అంచనాలు చూడండి.
Field robotics|खेती में रोबोटिक्स|వ్యవసాయ రోబోటిక్స్
Monitoring for ground vehicles and drones is planned.|वाहनों और ड्रोन की निगरानी की सुविधा प्रस्तावित है।|వాహనాలు, డ్రోన్ల పర్యవేక్షణ ప్రణాళికలో ఉంది.
Plan around your acreage.|रकबे के अनुसार योजना चुनें।|విస్తీర్ణాన్ని బట్టి పథకం ఎంచుకోండి.
Compare monthly subscriptions for your farm. Rates are temporary examples in Indian rupees. Hardware, installation and taxes are excluded.|मासिक योजनाओं की तुलना करें। भारतीय रुपये में दरें अस्थायी हैं। उपकरण, स्थापना और कर अलग हैं।|నెలవారీ పథకాలను పోల్చండి. రూపాయల్లో చూపిన ధరలు తాత్కాలికం. పరికరాలు, అమరిక, పన్నులు అదనం.
Digital Twin|डिजिटल ट्विन|డిజిటల్ ట్విన్
Automation|स्वचालन|ఆటోమేషన్
Zone A|क्षेत्र A|జోన్ A
Zone B|क्षेत्र B|జోన్ B
Zone C|क्षेत्र C|జోన్ C
{zone} · {duration} estimated|{zone} · अनुमानित अवधि {duration}|{zone} · అంచనా వ్యవధి {duration}
Available|उपलब्ध|అందుబాటులో ఉంది
Choose a plan|योजना चुनें|పథకాన్ని ఎంచుకోండి
Optional. Send your details for a response from Cultinex.|वैकल्पिक। Cultinex से जवाब पाने के लिए अपना विवरण भेजें।|ఐచ్ఛికం. Cultinex నుంచి సమాధానం కోసం మీ వివరాలను పంపండి.
Request a Digital Twin quote|डिजिटल ट्विन की कीमत पूछें|డిజిటల్ ట్విన్ ధర వివరాలు అడగండి
Register interest in Automation|स्वचालन में रुचि दर्ज करें|ఆటోమేషన్‌పై ఆసక్తి నమోదు చేయండి
Digital Twin quote request|डिजिटल ट्विन मूल्य अनुरोध|డిజిటల్ ట్విన్ ధర అభ్యర్థన
Automation interest|स्वचालन में रुचि|ఆటోమేషన్‌పై ఆసక్తి
Example rates. The estimate uses the entered area and rounds to the nearest paise. Hardware, installation and taxes are excluded.|दरें उदाहरण हैं। दर्ज रकबे से शुल्क की गणना कर निकटतम पैसे तक पूर्णांकित किया जाता है। उपकरण, स्थापना और कर अलग हैं।|ఇవి ఉదాహరణ ధరలు. నమోదు చేసిన విస్తీర్ణంతో ధరను లెక్కించి సమీప పైసాకు సవరిస్తాం. పరికరాలు, అమరిక, పన్నులు అదనం.
Estimated seasonal savings|मौसमी बचत का अनुमान|సీజన్‌లో అంచనా ఆదా
Illustrative savings per acre per growing season: ₹100 on pesticides and ₹200 on labour. Actual savings depend on the crop and farm.|प्रति एकड़ प्रति मौसम अनुमानित बचत कीटनाशकों पर ₹100 और मज़दूरी पर ₹200 है। वास्तविक बचत फसल और खेत पर निर्भर करती है।|ఒక సీజన్‌లో ఎకరాకు పురుగుమందులపై ₹100, కూలీపై ₹200 ఆదా ఉదాహరణ. నిజమైన ఆదా పంట, పొలంపై ఆధారపడుతుంది.
Pesticides|कीटनाशक|పురుగుమందులు
Labour|मज़दूरी|కూలీ
Total|कुल|మొత్తం
Review irrigation recommendations and water your fields yourself.|सिंचाई के सुझाव देखकर अपने खेत में खुद पानी दें।|సూచనలు చూసి మీరే పొలానికి నీరు పెట్టండి.
Automation · Planned|स्वचालन · प्रस्तावित|ఆటోమేషన్ · ప్రణాళికలో
Automation (planned)|स्वचालन (प्रस्तावित)|ఆటోమేషన్ (ప్రణాళికలో)
Digital Twin insights plus automated irrigation tasks with compatible equipment. Register interest for future availability.|डिजिटल ट्विन के सुझाव और संगत उपकरणों से स्वचालित सिंचाई। भविष्य के लिए रुचि दर्ज करें।|డిజిటల్ ట్విన్ సూచనలతో పాటు అనుకూల పరికరాలతో స్వయంచాలక నీటిపారుదల. మీ ఆసక్తిని నమోదు చేయండి.
Estimated monthly subscription|अनुमानित मासिक शुल्क|అంచనా నెలవారీ రుసుము
Area in acres|क्षेत्रफल (एकड़)|విస్తీర్ణం (ఎకరాలు)
What do you grow?|आप क्या उगाते हैं?|మీరు ఏ పంటలు పండిస్తారు?
Select all that apply. Pricing uses your total acreage.|सभी लागू फ़सलें चुनें। कीमत कुल रकबे पर आधारित है।|అన్ని పంటలను ఎంచుకోండి. ధర మొత్తం విస్తీర్ణంపై ఆధారపడుతుంది.
Rice|धान|వరి
Wheat|गेहूँ|గోధుమ
Maize|मक्का|మొక్కజొన్న
Cotton|कपास|పత్తి
Sugarcane|गन्ना|చెరకు
Millets|मोटे अनाज|చిరుధాన్యాలు
Pulses|दालें|పప్పుధాన్యాలు
Groundnut|मूँगफली|వేరుశెనగ
Vegetables|सब्ज़ियाँ|కూరగాయలు
Fruits|फल|పండ్లు
Other crop (optional)|अन्य फ़सल (वैकल्पिक)|ఇతర పంట (ఐచ్ఛికం)
e.g. Turmeric|जैसे हल्दी|ఉదా. పసుపు
Request a quote|कीमत पूछें|ధర వివరాలు అడగండి
Username|यूज़रनेम|వినియోగదారు పేరు
Use 3–30 letters (A–Z), numbers or underscores.|3–30 अक्षर (A–Z), अंक या अंडरस्कोर इस्तेमाल करें।|3–30 అక్షరాలు (A–Z), అంకెలు లేదా అండర్‌స్కోర్లు వాడండి.
Username already taken. Choose another.|यह यूज़रनेम पहले से लिया गया है। दूसरा चुनें।|ఈ వినియోగదారు పేరు ఇప్పటికే వాడుకలో ఉంది. మరొకటి ఎంచుకోండి.
Enter a valid email address.|सही ईमेल पता दर्ज करें।|సరైన ఇమెయిల్ చిరునామా ఇవ్వండి.
Enter at least two characters for your name.|नाम में कम से कम दो अक्षर लिखें।|పేరులో కనీసం రెండు అక్షరాలు ఇవ్వండి.
Full name|पूरा नाम|పూర్తి పేరు
Email|ईमेल|ఇమెయిల్
Farm needs (optional)|खेत की ज़रूरतें (वैकल्पिक)|పొలం అవసరాలు (ఐచ్ఛికం)
Location or questions|स्थान या सवाल|ప్రాంతం లేదా ప్రశ్నలు
Cultinex saves your contact and farm details so our team can respond to your request.|जवाब देने के लिए Cultinex आपके संपर्क और खेत का विवरण सहेजता है।|మీకు జవాబు ఇవ్వడానికి Cultinex మీ సంప్రదింపు, పొలం వివరాలను భద్రపరుస్తుంది.
Send inquiry →|पूछताछ भेजें →|విచారణ పంపండి →
Building a more connected view of agriculture.|खेती की जानकारी एक जगह।|వ్యవసాయ సమాచారం ఒకేచోట.
/acre/month|/एकड़/माह|/ఎకరం/నెల
/month|/माह|/నెల
per year|प्रति वर्ष|సంవత్సరానికి
Review irrigation estimates by zone, compare subscription costs and plan your farm budget with Cultinex.|Cultinex पर हर हिस्से के सिंचाई अनुमान देखें, सदस्यता शुल्क की तुलना करें और खेती का बजट बनाएँ।|Cultinexలో ప్రాంతాల వారీగా సాగునీటి అంచనాలు చూసి, చందా ఖర్చులు పోల్చి, సాగు బడ్జెట్ రూపొందించండి.
Meet the Cultinex team and learn why farm costs, water quality and health shape our work.|Cultinex की टीम से मिलें और जानें कि खेती का खर्च, पानी की गुणवत्ता और स्वास्थ्य हमारे काम को कैसे दिशा देते हैं।|Cultinex బృందాన్ని కలవండి. సాగు ఖర్చులు, నీటి నాణ్యత, ఆరోగ్యం మా పనికి ఎలా దిశ చూపుతాయో తెలుసుకోండి.
Today we focus on irrigation. Farmers can compare water estimates across zones before deciding where to irrigate and how to budget for it.|आज हमारा ध्यान सिंचाई पर है। किसान खेत के अलग-अलग हिस्सों में पानी की अनुमानित ज़रूरत की तुलना करके तय कर सकते हैं कि कहाँ सिंचाई करें और कितना बजट रखें।|ప్రస్తుతం మేము సాగునీటిపై దృష్టి పెడుతున్నాం. రైతులు వేర్వేరు ప్రాంతాల నీటి అంచనాలను పోల్చి ఎక్కడ నీరు పెట్టాలో, ఎంత ఖర్చు కేటాయించాలో నిర్ణయించుకోవచ్చు.
Soil node|मिट्टी का सेंसर|నేల సెన్సర్
Example|उदाहरण|ఉదాహరణ
Simulation only. No recommendation for your farm.|केवल सिमुलेशन। आपके खेत के लिए सुझाव नहीं।|ఇది నమూనా మాత్రమే. మీ పొలానికి సిఫార్సు కాదు.
Simulation results are withheld pending review.|समीक्षा पूरी होने तक सिमुलेशन के परिणाम नहीं दिखाए जाएँगे।|సమీక్ష పూర్తయ్యే వరకు నమూనా ఫలితాలు చూపించము.
Enter a positive decimal number.|शून्य से बड़ी संख्या भरें।|సున్నా కంటే పెద్ద సంఖ్యను నమోదు చేయండి.
Use at most {n} decimal places.|दशमलव के बाद अधिकतम {n} अंक भरें।|దశాంశ బిందువు తర్వాత గరిష్ఠంగా {n} అంకెలు నమోదు చేయండి.
Enter {min} to {max} {unit}.|{min} से {max} {unit} तक भरें।|{min} నుంచి {max} {unit} వరకు నమోదు చేయండి.
Approximate conversion.|इकाई बदलने पर लगभग मान।|ఇది సుమారు మార్పిడి విలువ.
Estimate based on {n} acres (nearest 0.01 acre).|अनुमान का आधार {n} एकड़ है (निकटतम 0.01 एकड़ तक)।|అంచనా కోసం {n} ఎకరాలు తీసుకున్నాం (సమీప 0.01 ఎకరానికి).
Enter a valid area|सही क्षेत्रफल भरें|సరైన విస్తీర్ణం ఇవ్వండి
FARMER WORKSPACE|किसान कार्यक्षेत्र|రైతు కార్యస్థలం
CULTINEX WORKSPACE|Cultinex कार्यक्षेत्र|Cultinex కార్యస్థలం
Create your account|अपना खाता बनाएँ|మీ ఖాతా తెరవండి
Password|पासवर्ड|పాస్‌వర్డ్
Confirm password|पासवर्ड दोहराएँ|పాస్‌వర్డ్ నిర్ధారించండి
Use at least 12 characters including letters and numbers.|कम से कम 12 वर्ण रखें, अक्षर और अंक शामिल करें।|అక్షరాలు, అంకెలతో కనీసం 12 అక్షరాలు వాడండి.
Cultinex saves your name, username and email for account access. An administrator assigns your farms separately.|Cultinex खाते के लिए आपका नाम, यूज़रनेम और ईमेल सहेजता है। प्रशासक आपके खेत अलग से जोड़ता है।|ఖాతా కోసం Cultinex మీ పేరు, వినియోగదారు పేరు, ఇమెయిల్ భద్రపరుస్తుంది. నిర్వాహకులు మీ పొలాలను విడిగా కేటాయిస్తారు.
Create account|खाता बनाएँ|ఖాతా తెరవండి
Sign in to Cultinex →|Cultinex में साइन इन करें →|Cultinexలో సైన్ ఇన్ చేయండి →
Administrator code (if enrolled)|प्रशासक कोड (यदि पंजीकृत हैं)|నిర్వాహక కోడ్ (నమోదైతే)
Authenticator or recovery code|प्रमाणीकरण या रिकवरी कोड|ప్రామాణీకరణ లేదా రికవరీ కోడ్
New to Cultinex?|Cultinex पर नए हैं?|Cultinexకి కొత్తా?
Sign up →|खाता बनाएँ →|నమోదు →
Refresh|ताज़ा करें|తాజా సమాచారం
My farms|मेरे खेत|నా పొలాలు
All farms|सभी खेत|అన్ని పొలాలు
Irrigation estimate|सिंचाई अनुमान|నీటిపారుదల అంచనా
Irrigation estimate unavailable.|सिंचाई अनुमान उपलब्ध नहीं है।|నీటిపారుదల అంచనా అందుబాటులో లేదు.
No farms assigned yet.|अभी कोई खेत नहीं जोड़ा गया है।|ఇంకా పొలాలు కేటాయించలేదు.
PLATFORM ADMINISTRATOR|प्लैटफ़ॉर्म प्रशासक|వేదిక నిర్వాహకులు
Pricing inquiries|कीमत संबंधी पूछताछ|ధర విచారణలు
View latest|नवीनतम देखें|తాజావి చూడండి
Older inquiries|पुरानी पूछताछ|పాత విచారణలు
Add farm|खेत जोड़ें|పొలం జోడించండి
Farm name|खेत का नाम|పొలం పేరు
Location|स्थान|ప్రాంతం
Create farm|खेत बनाएँ|పొలం నమోదు
Add farmer|किसान जोड़ें|రైతును జోడించండి
Assign farmer|किसान चुनें|రైతును కేటాయించండి
Farmer ID|किसान आईडी|రైతు ఐడీ
Farm|खेत|పొలం
Assign farm|खेत सौंपें|పొలం కేటాయించండి
Select a farm|खेत चुनें|పొలం ఎంచుకోండి
Saving…|सहेजा जा रहा है…|భద్రపరుస్తున్నాం…
Passwords do not match.|पासवर्ड मेल नहीं खाते।|పాస్‌వర్డ్‌లు సరిపోలలేదు.
Account created. Sign in to continue.|खाता बन गया। साइन इन करें।|ఖాతా తెరిచారు. సైన్ ఇన్ చేయండి.
Inquiry|पूछताछ|విచారణ
saved. Thank you for contacting Cultinex.|सहेजी गई। Cultinex से संपर्क करने के लिए धन्यवाद।|భద్రపరిచాం. Cultinexని సంప్రదించినందుకు ధన్యవాదాలు.`;
  const messages = new Map(copy.split("\n").map(row => {
    const [en, hi, te] = row.split("|");
    return [en, {en, hi, te}];
  }));
  window.translate = key => messages.get(key)?.[prefs.language] ?? key;

  document.addEventListener("DOMContentLoaded", () => {
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "preferences";
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="1.6" fill="none"><path d="M2 7h5m6 0h9M2 17h10m6 0h4"/><circle cx="10" cy="7" r="3"/><circle cx="15" cy="17" r="3"/></svg><span>Settings</span>';
    document.querySelector("header").append(trigger);
    const dialog = document.createElement("dialog");
    dialog.setAttribute("aria-labelledby", "settings-heading");
    dialog.innerHTML = `
      <h2 id="settings-heading">Settings</h2>
      <label>Language<select name="language">
        <option value="en">English</option><option value="hi">हिन्दी</option><option value="te">తెలుగు</option>
      </select></label>
      <label>Appearance<select name="theme">
        <option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option>
      </select></label>
      <a class="settings-link" href="/app/profile.html" hidden>My profile</a>
      <a class="settings-link" href="/app/change-password.html" hidden>Change password</a>
      <button class="button button-primary">Done</button>`;
    document.body.append(dialog);
    trigger.onclick = async () => {
      const links = dialog.querySelectorAll(".settings-link");
      for (const link of links) link.hidden = !document.body.dataset.accountSettings;
      if (!dialog.open) dialog.showModal();
      try {
        const response = await fetch("/api/v1/auth/me", {cache:"no-store",credentials:"same-origin"});
        if (response.ok || response.status === 401)
          for (const link of links) link.hidden = !response.ok;
      } catch { /* Keep the current page's known session state while offline. */ }
    };
    document.addEventListener("click", event => {
      const box = event.target;
      if (!(box instanceof HTMLDialogElement) || !box.open) return;
      const r = box.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) box.close();
    });
    dialog.querySelector("button").onclick = () => dialog.close();
    const nodes = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.parentElement.closest("#person,#farms,#codes,#secret,#leads,#choices")) continue;
      const key = node.data.trim();
      if (messages.has(key)) nodes.push([node, key, node.data]);
    }
    const placeholders = Array.from(document.querySelectorAll("[placeholder]"), el => [el, el.placeholder]);
    const sampleHour = document.querySelector("#sample-hour");
    const description = document.querySelector('meta[name="description"]');
    const originalDescription = description?.content;
    function update() {
      appearance();
      if (sampleHour) sampleHour.textContent = new Intl.NumberFormat(root.lang + "-IN", {
        style: "unit", unit: "hour", unitDisplay: "short"
      }).format(1);
      if (description) description.content = translate(originalDescription);
      trigger.setAttribute("aria-label", translate("Settings"));
      document.querySelector(".menu-toggle")?.setAttribute("aria-label", translate("Toggle navigation"));
      for (const [node, key, original] of nodes) node.data = original.replace(key, translate(key));
      for (const [el, key] of placeholders) el.placeholder = translate(key);
      window.dispatchEvent(new Event("kultiva-settings"));
    }
    for (const select of dialog.querySelectorAll("select")) {
      select.value = prefs[select.name];
      select.onchange = () => {
        prefs[select.name] = select.value;
        try { localStorage.setItem(storageKey, JSON.stringify(prefs)); } catch {}
        update();
      };
    }
    update();
  });
})();
