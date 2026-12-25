// Words on the Sahayak Line page, and the filter that hides ID numbers in the transcript.

const D = '[0-9०-९]';
const NUMBER = new RegExp(`${D}(?:[\\s.,-]*${D}){7,}`, 'g');           // Aadhaar, account and phone numbers
const PAN = /\b[A-Z]{5}[\s-]?\d{4}[\s-]?[A-Z]\b/gi;
const EPIC = /\b[A-Z]{3}[\s-]?\d{7}\b/gi;

export function mask(text) {
  return String(text)
    .replace(PAN, '[removed]')
    .replace(EPIC, '[removed]')
    .replace(NUMBER, n => /^1800/.test(n) ? n : '[removed]');           // 1800 numbers are public helplines
}

export const WORDS = {
  'mr-IN': {
    sdk: 'Marathi', title: 'सहायक लाइन', back: 'अर्जीकडे परत',
    intro: 'फोनवर बोलतो तसे बोला. अर्जी सहायक तुम्हाला सरकारी कामाची पुढची पायरी सांगेल.',
    privacy: 'तुमचा आवाज Sarvam AI कडे जातो. आधार, पॅन, मतदार ओळखपत्र क्रमांक किंवा OTP सांगू नका.',
    call: 'कॉल करा', again: 'पुन्हा कॉल करा', end: 'कॉल संपवा', mute: 'माइक बंद करा', unmute: 'माइक सुरू करा',
    idle: 'कॉलसाठी तयार', connecting: 'कॉल जोडत आहे…', listening: 'बोला, मी ऐकत आहे', speaking: 'अर्जी बोलत आहे',
    muted: 'तुमचा माइक बंद आहे', ended: 'कॉल संपला', you: 'तुम्ही', arzi: 'अर्जी',
    greeting: 'नमस्कार, मी अर्जी सहायक. तुम्हाला कोणत्या सरकारी कामात मदत हवी आहे?',
    e_mic: 'माइक वापरता आला नाही. ब्राउझरमध्ये माइकची परवानगी द्या आणि पुन्हा कॉल करा.',
    e_busy: 'सध्या खूप कॉल सुरू आहेत. काही मिनिटांनी पुन्हा प्रयत्न करा.',
    e_setup: 'सहायक लाइन अजून सुरू झालेली नाही. तोपर्यंत अर्जीला विचारा.',
    e_connect: 'कॉल जोडता आला नाही. इंटरनेट तपासा आणि पुन्हा कॉल करा.',
    e_dropped: 'कॉल मध्येच तुटला. पुन्हा कॉल करा.', e_long: '10 मिनिटे झाल्यामुळे कॉल संपला. पुन्हा कॉल करू शकता.',
  },
  'hi-IN': {
    sdk: 'Hindi', title: 'सहायक लाइन', back: 'अर्ज़ी पर वापस',
    intro: 'जैसे फ़ोन पर बात करते हैं, वैसे बोलिए. अर्ज़ी सहायक आपको सरकारी काम का अगला कदम बताएगा.',
    privacy: 'आपकी आवाज़ Sarvam AI को जाती है. आधार, पैन, वोटर आईडी नंबर या OTP न बताएं.',
    call: 'कॉल करें', again: 'फिर से कॉल करें', end: 'कॉल खत्म करें', mute: 'माइक बंद करें', unmute: 'माइक चालू करें',
    idle: 'कॉल के लिए तैयार', connecting: 'कॉल जोड़ रहे हैं…', listening: 'बोलिए, मैं सुन रहा हूं', speaking: 'अर्ज़ी बोल रहा है',
    muted: 'आपका माइक बंद है', ended: 'कॉल खत्म हुई', you: 'आप', arzi: 'अर्ज़ी',
    greeting: 'नमस्कार, मैं अर्ज़ी सहायक हूं. आपको किस सरकारी काम में मदद चाहिए?',
    e_mic: 'माइक नहीं चला. ब्राउज़र में माइक की अनुमति दें और फिर से कॉल करें.',
    e_busy: 'अभी बहुत सारी कॉल चल रही हैं. कुछ मिनट बाद फिर कोशिश करें.',
    e_setup: 'सहायक लाइन अभी शुरू नहीं हुई है. तब तक अर्ज़ी से पूछें.',
    e_connect: 'कॉल नहीं जुड़ी. इंटरनेट जांचें और फिर से कॉल करें.',
    e_dropped: 'कॉल बीच में कट गई. फिर से कॉल करें.', e_long: '10 मिनट पूरे होने पर कॉल खत्म हुई. आप फिर से कॉल कर सकते हैं.',
  },
  'en-IN': {
    sdk: 'English', title: 'Sahayak Line', back: 'Back to Arzi',
    intro: 'Talk as you would on the phone. Arzi Sahayak tells you the next step for your government paperwork.',
    privacy: 'Your voice goes to Sarvam AI. Don’t say Aadhaar, PAN or voter ID numbers, or an OTP.',
    call: 'Call', again: 'Call again', end: 'End call', mute: 'Mute', unmute: 'Unmute',
    idle: 'Ready to call', connecting: 'Connecting…', listening: 'Go ahead, I’m listening', speaking: 'Arzi is speaking',
    muted: 'Your microphone is off', ended: 'Call ended', you: 'You', arzi: 'Arzi',
    greeting: 'Hello, I am Arzi Sahayak. Which government paperwork do you need help with?',
    e_mic: 'The microphone didn’t work. Allow it in your browser, then call again.',
    e_busy: 'Too many calls right now. Please try again in a few minutes.',
    e_setup: 'The Sahayak Line isn’t set up yet. Ask Arzi in the meantime.',
    e_connect: 'The call didn’t connect. Check your internet and call again.',
    e_dropped: 'The call was cut off. Please call again.', e_long: 'The call ended after 10 minutes. You can call again.',
  },
};
