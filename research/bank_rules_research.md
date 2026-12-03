## How to infer a country from a string

A structurally valid IBAN is the strongest string-only country clue: its first two letters are the ISO country prefix, followed by two check digits and a country-specific BBAN. The registered country format fixes the IBAN length and the BBAN’s character classes and field positions; the bank identifier is at a country-specific position, so the prefix alone does not identify the bank. For the check, move the first four characters to the end, convert letters A=10 through Z=35, and require the resulting number modulo 97 to equal 1. Spaces are commonly inserted every four characters for display; validate the normalized, unspaced string.

A valid checksum and format indicate a plausible identifier, not that an account exists or is open. Domestic account numbers and routing codes are often ambiguous without a country-specific directory, and the same digit string can fit more than one system. Treat prefix/length tests as candidate classification, not proof of country or ownership.

## 1. IBAN countries

Use the SWIFT IBAN Registry as the implementation source of truth for every registered country: it specifies each country’s fixed length, BBAN pattern and bank-identifier position. Its syntax uses `!` for fixed length, `n` for digits, `a` for letters and `c` for alphanumeric characters. Examples below show why the country layout must be applied after reading the two-letter prefix:

| Country | Total length and BBAN layout (positions counted within BBAN) |
|---|---|
| AE, United Arab Emirates | 23 characters total; BBAN `3n16n`; bank identifier is BBAN positions 1–3. |
| BR, Brazil | 29 total; BBAN `8n5n10n1a1c`; bank identifier positions 1–8 and branch positions 9–13. |
| DE, Germany | 22 total; BBAN `8n10n`; bank identifier positions 1–8. |
| ES, Spain | 24 total; BBAN `4n4n1n1n10n`; bank identifier positions 1–4, branch positions 5–8, then two national control digits and a 10-digit account field. |
| GB, United Kingdom | 22 total; BBAN `4a6n8n`; four-letter bank identifier, six-digit sort code, eight-digit account number. |
| RU, Russia | 33 total; BBAN `9n5n15c`; nine-digit bank identifier at positions 1–9 and five-digit branch/account-prefix field at 10–14. |
| SA, Saudi Arabia | 24 total; BBAN `2n18c`; bank identifier at BBAN positions 1–2. |
| TR, Türkiye | 26 total; BBAN `5n1n16c`; bank identifier at BBAN positions 1–5. |

IBAN lengths vary by country: for example, Belgium is 16, Germany 22, France 27, Brazil 29, and Malta 31 characters. EU/EEA and other registry-country layouts should be loaded from the registry rather than inferred from a shared regional pattern; IBAN does not imply EU/EEA membership. An internal bank code may map to a bank only after lookup against the relevant national directory; it is not a globally meaningful bank prefix.

## 2. United States

An ABA routing number is exactly nine digits, conventionally `XXXXYYYYC`: four-digit Federal Reserve routing symbol, four-digit institution identifier, and final check digit. The checksum is valid when `(3×(d1+d4+d7) + 7×(d2+d5+d8) + d3+d6+d9) mod 10 = 0`. Prefixes 01–12 are the regular Federal Reserve district series; 00 is government use, 21–32 are legacy thrift series, 61–72 are special-purpose electronic transaction identifiers, and 80 is travelers’ checks. The 21–32 thrift assignments ceased in 1985, so treat those and other special ranges as historical/special-purpose clues, not a universal bank-location decoder.

The account number is separate from the routing number and has no national fixed length or universal structure; reported account-number lengths vary by institution, and a routing number plus account number is needed for domestic routing. Common written representation is routing and account digits as separate fields; preserve leading zeros and do not assume a hyphenated string has a unique parse.

## 3. United Kingdom

The domestic pair is a six-digit sort code plus an eight-digit account number; sort codes are often printed `12-34-56`, and short account numbers may be zero-padded by the bank to eight digits. The sort code identifies the bank/branch; its first two digits are a bank clue, but use a current sort-code directory for precise assignment. UK account validation is not one universal checksum: Vocalink rules include modulus 10, modulus 11 and double-alternate methods with sort-code-specific weights and exceptions. The double-alternate method doubles alternating digits across sort code and account number, sums the resulting individual digits and checks divisibility by the specified modulus; use the published weight table for the sort-code range.

## 4. Canada

Canadian EFT routing information combines a five-digit transit (branch) number and a three-digit institution number; the electronic routing form is commonly nine digits, with a leading zero followed by institution and transit fields (for example, `0` + `001` + `00261` = `000100261`). The written cheque form may show transit and institution separately, such as `00261-001`. Account-number lengths are bank-specific; one major-bank example uses seven digits, so do not impose that as a Canada-wide rule.

## 5. Australia and New Zealand

**Australia:** BSB is six digits, usually written `XXX-XXX`; conventionally the first two identify the institution, the third historically indicates state/territory, and the last three identify the branch. Historical state-digit mapping: 2 NSW/ACT, 3 Victoria, 4 Queensland, 5 South Australia/Northern Territory, 6 Western Australia, 7 Tasmania. This is a convention, not a guaranteed present-day location decoder; registered BSB data is the appropriate lookup. Account number length depends on the institution; the available sources establish nine digits for one guidance context, not a universal Australian length.

**New Zealand:** Domestic account strings are commonly 15 or 16 digits, grouped `BB-bbbb-AAAAAAA-SS` or `BB-bbbb-AAAAAAA-SSS`: two-digit bank, four-digit branch, seven-digit account and a two- or three-digit suffix. A common 16-digit representation is `12-1234-1234567-123`; account suffix length and leading-zero treatment matter, so preserve the printed value. Bank prefixes can identify a candidate institution, but branch ranges are bank-specific.

## 6. Japan

For ordinary domestic transfers, provide a four-digit financial-institution code, three-digit branch code, account type and usually a seven-digit account number; keep leading zeros. Account type is a separate field, not a country marker; one payment specification encodes savings as `1`, current as `2`, special savings as `4`, and other as `9` for its specified interface. Japan Post Bank has a different symbol/number format that must be converted for interbank transfer; it is not safe to parse as the ordinary bank/branch/account sequence. The seven-digit bank-plus-branch code is sometimes called the Zengin code; it does not include the account number.

## 7. India

IFSC is 11 characters: positions 1–4 are bank letters, position 5 is `0`, and positions 6–11 are alphanumeric branch characters. It is the branch-routing identifier for domestic NEFT and related transfers, and the first four letters identify a bank only when matched against the IFSC directory. The customer account number is a separate field; there is no uniform account-number pattern across banks, with reported lengths varying roughly 9–18 digits and some institutions using letters or bank-specific structures. Do not infer Indian country or bank from the account number alone.

## 8. China

A mainland Chinese bank-card number is a payment-card number, not the domestic account number. UnionPay card numbers commonly fall in the 16–19 digit range; the leading IIN/BIN identifies an issuer/network range, and card-number check digits are commonly Luhn-validated. A matching BIN or Luhn digit does not establish that the underlying deposit account is in China or identify a bank account.

CNAPS is a separate domestic bank/branch routing code, generally 12 digits: three-digit institution/category code, four-digit region code, four-digit branch code and final verification digit, with the full code requiring directory validation. Do not treat the CNAPS value as an account number; CNAPS is the route identifier and the beneficiary account number is separate. A source directory result described its format as 12 digits, but the cited materials do not establish a sufficiently precise, independently corroborated checksum formula to implement here.

## 9. Hong Kong, Singapore, Malaysia, Indonesia, Thailand, Vietnam, Philippines and South Korea

**Hong Kong:** local transfers use a three-digit bank/clearing code plus an account number; the account field commonly includes a three-digit branch code and bank account number, with combined account/branch length typically 9–12 digits. Written forms may use hyphens between bank, branch and account fields. Bank code examples include HSBC `004` and Hang Seng `024`; banks can have multiple codes, so a directory lookup is needed.

**Singapore:** account numbers are bank-specific; common examples are DBS 10 digits and POSB 9 digits. Under older Interbank GIRO instructions, bank code and branch code were separate fields; some current FAST/GIRO flows use BIC or account number alone, while particular receiving banks still require branch digits prefixed to the account string. Examples include DBS bank code `7171` and branch code taken from the first three account digits, and POSB branch code `081`. Do not apply one national account-length or checksum rule.

**Malaysia:** domestic account lengths vary by institution and product; a bank’s own IBG/DuitNow table gives examples including 12-digit Affin accounts, 15-digit Alliance accounts and varying UOB current-account lengths. Bank identifiers and account parsing must therefore be directory- and institution-specific; no single account-string prefix or checksum is established here.

**Indonesia:** a domestic bank code is often a separate three-digit transfer field; examples include BRI `002`, Mandiri `008`, BNI `009`, BCA `014` and Maybank `016`. One payment-format reference allows account fields of 1–16 digits, but does not establish one common account-number structure or check digit.

**Thailand:** bank code examples are three digits (including Bangkok Bank `002`, Kasikornbank `004` and Krung Thai `006`); account numbers do not have a fixed national format and vary by bank. No national account checksum is established here.

**Vietnam:** bank and payment identifiers are system-specific; the available source gives NAPAS participant routing codes such as `970407` for Techcombank and `970436` for Vietcombank, but does not establish a uniform account-number length, structure or checksum.

**Philippines:** domestic transfer systems can route using alternate aliases such as a mobile number or other payment address, but the available sources do not establish a universal bank-account length, bank/branch-code layout or checksum for account-number-only classification. **South Korea:** bank-code examples exist, including `004` for Kookmin Bank and `020` for Woori Bank, but the available sources do not establish a universal domestic account-string length, field layout or checksum.

## 10. Mexico

CLABE is exactly 18 digits, usually grouped `3-3-11-1`: bank code (digits 1–3), plaza/location (4–6), account number (7–17), check digit (18). To calculate the check digit, multiply the first 17 digits from left to right by repeating weights `3,7,1`; reduce each product modulo 10, sum those reduced products, then compute `(10 − (sum mod 10)) mod 10`. The result must equal digit 18. The first three digits identify a bank only through the bank-code directory; CLABE check validity does not prove account ownership or existence.

## 11. Brazil

Brazilian IBAN is 29 characters: `BR` + two IBAN check digits + an eight-digit bank identifier + five-digit branch + ten-digit account + one account-type character + one final alphanumeric character, as specified in the IBAN BBAN pattern. Apply the IBAN MOD-97 test to the full IBAN, not to an isolated domestic account field. Domestic agency/conta representations and their check-digit rules are bank-specific; a payment-format example separates bank code, branch, account number and account-type code, but the available evidence does not establish a universal domestic three-digit-bank-code/check-digit layout. Pix keys are not account-number formats: supported key types include CPF (11 digits), CNPJ (14 digits), email, phone and a random UUID-style key.

## 12. Russia and other notable systems

Russia’s domestic beneficiary account is commonly 20 digits, while BIK is a separate nine-digit bank identifier. A BIK and account number are distinct fields; the BIK is not a checksum of the beneficiary account. The Russian IBAN is 33 characters: `RU` + two check digits + nine-digit BIK + five-digit field + 15-character account field; its IBAN check digits use the standard MOD-97 rule. Printed IBANs may be grouped in blocks of four; domestic account and BIK are normally supplied separately. The exact interpretation of currency/type digits within a domestic Russian 20-digit account is not established here; do not assign a currency from a guessed digit position.

## Implementation implications

Keep identifiers as strings, preserve leading zeroes, and normalize only permitted presentation separators (for example spaces or hyphens) before testing. Prefer exact fixed-format signatures—IBAN country prefix plus registered length/pattern, ABA nine-digit checksum, CLABE 18-digit checksum, or country-specific routing-code-plus-account fields—over account-number length alone. For domestic-only values, return a ranked set of candidate countries unless a fixed country-specific code and its directory/check rule both match; many account numbers have no universal checksum and cannot deterministically identify a country from digits alone.