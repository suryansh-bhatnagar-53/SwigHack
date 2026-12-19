// Apka AI's words on the page, in the chat's language: "en", "hinglish" (Hindi in Latin letters)
// or "hi" (Devanagari). The backend sends the language with each reply (services/apka_ai.py).
// Pure (no imports) so tests/test_apka_ai_natural.py can run it with Node: every quick reply below
// must be understood by the backend's rules, and the invite message must hold the code and link.

export const LANGS = ["en", "hinglish", "hi"];

// Tappable answers for the question being asked (the same order as services/apka_ai.missing).
export const CHIPS = {
  en: {
    who: ["Just me", "Make a squad with friends"],
    food: ["Biryani", "Something spicy", "Pizza", "Light and healthy", "Rolls"],
    veg: ["Veg", "Non-veg"],
    budget: ["₹150", "₹250", "₹400"],
    time: ["By 9 PM", "By 10 PM", "No rush"],
  },
  hinglish: {
    who: ["Sirf mere liye", "Dosto ke saath squad"],
    food: ["Biryani", "Kuch spicy", "Pizza", "Halka khana", "Rolls"],
    veg: ["Veg", "Non-veg"],
    budget: ["₹150", "₹250", "₹400"],
    time: ["9 baje tak", "10 baje tak", "Koi jaldi nahi"],
  },
  hi: {
    who: ["सिर्फ़ मेरे लिए", "दोस्तों के साथ स्क्वॉड"],
    food: ["बिरयानी", "कुछ तीखा", "पिज़्ज़ा", "हल्का खाना", "रोल"],
    veg: ["वेज", "नॉन-वेज"],
    budget: ["₹150", "₹250", "₹400"],
    time: ["रात 9 बजे तक", "रात 10 बजे तक", "कोई जल्दी नहीं"],
  },
};

// After "Make the squad": what to do next (MIN_READY_TO_PLAN in services/lobby.py is 2).
export const NEXT_STEP = {
  en: "Send this to your friends. When 2 of you are ready, tap “Plan our order” on the Squad page.",
  hinglish: "Yeh dosto ko bhejo. Jab 2 log ready ho jaayein, Squad page pe “Plan our order” dabao.",
  hi: "यह दोस्तों को भेजो। जब 2 लोग तैयार हों, Squad पेज पर “Plan our order” दबाओ।",
};

export const SQUAD_MADE = {
  en: "Your squad is ready!",
  hinglish: "Aapka squad ready hai!",
  hi: "आपका स्क्वॉड तैयार है!",
};

/**
 * The message to paste into WhatsApp (or any chat), in the chat's language.
 * spot = the squad's delivery spot; due = the squad deadline's label from the server ("9:00 PM"),
 * or null when nobody set one. The browser does no time maths here.
 */
export function inviteMessage(lang, { code, link, spot, due }) {
  if (lang === "hinglish") {
    return [
      "SquadSync pe mere food squad mein aa jao!",
      `Code: ${code}`,
      `Link: ${link}`,
      `Delivery: ${spot}${due ? `, ${due} tak` : ""}.`,
      "Link kholo, apna budget aur kya khaana hai daal do, phir saath mein order plan karte hain.",
    ].join("\n");
  }
  if (lang === "hi") {
    return [
      "SquadSync पर मेरे फ़ूड स्क्वॉड में जुड़ो!",
      `कोड: ${code}`,
      `लिंक: ${link}`,
      `डिलीवरी: ${spot}${due ? `, ${due} तक` : ""}।`,
      "लिंक खोलो, अपना बजट और क्या खाना है डालो, फिर साथ में ऑर्डर प्लान करते हैं।",
    ].join("\n");
  }
  return [
    "Join my food squad on SquadSync!",
    `Code: ${code}`,
    `Link: ${link}`,
    `Delivering to ${spot}${due ? `, by ${due}` : ""}.`,
    "Open the link, add your budget and what you feel like eating, and we'll plan the order together.",
  ].join("\n");
}

export function textsFor(lang) {
  return LANGS.includes(lang) ? lang : "en";
}
