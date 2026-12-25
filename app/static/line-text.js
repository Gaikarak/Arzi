// Hides ID numbers in what is shown of a call.

const D = '[0-9०-९০-৯੦-੯૦-૯୦-୯௦-௯౦-౯೦-೯൦-൯]';
const NUMBER = new RegExp(`${D}(?:[\\s.,-]*${D}){7,}`, 'g');           // Aadhaar, account and phone numbers
const PAN = /\b[A-Z]{5}[\s-]?\d{4}[\s-]?[A-Z]\b/gi;
const EPIC = /\b[A-Z]{3}[\s-]?\d{7}\b/gi;

export function mask(text) {
  return String(text)
    .replace(PAN, '[removed]')
    .replace(EPIC, '[removed]')
    .replace(NUMBER, n => /^1800/.test(n) ? n : '[removed]');           // 1800 numbers are public helplines
}
