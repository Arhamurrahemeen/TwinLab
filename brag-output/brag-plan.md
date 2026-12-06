# TwinLab brag video: plan

**What it is:** Predictive maintenance for Pakistani plants and SMEs. Sensors clip onto critical machines, every machine gets a live 3D digital twin, and trouble goes to the owner's phone as a push alert in English and Roman Urdu.
**For:** plant owners (they get the alert on the phone) and maintenance heads (they use the dashboard and the wall TV).
**What sets it apart:** you see the machine itself, not a table about it, and status is a word, an icon, a pattern and a colour. Install is non-invasive and billing is in PKR.
**Visual hook:** a genset twin goes from calm to shaking, glowing red, DANGER, all inside the first second.
**Tone:** `default` (punchy and clean), styled in the project's own "Shade Card" system: indigo `#1B2F5E`, card `#EEF1F4`, danger `#C8281E`, and the Archivo font.
**Share caption:** see `share-copy.txt`.

## Angle
Machines give warning signs before they break, and TwinLab is what notices them. The video shows the real product at each step: the twin, the fleet dashboard, the push alert and the control-room TV.

## Real material reused
- `frontend/src/twin/Twin.jsx` + `stage.js` + `public/models/*.glb`: real three.js twins (glow, shake, spin).
- `frontend/src/screens/Fleet.jsx`, `FloorView.jsx`, `status.jsx`, `App.css`, `index.css`: rendered as-is, with `fetch` mocked to fictional fleet data.
- Alert copy comes from the real formats in `backend/push.py` and `backend/alerts.py` (`KHATRNAK: …`).
- Logo `assets/TwinLab_Transparent.png`. The wordmark is the real `.wm` markup.

## Privacy stand-ins
The seeded demo devices are named after a real company, so every machine and plant in the video is fictional: "Standby Genset 1", "Korangi Plant", "Faisalabad Mill". No contacts, phone numbers or vendor names are shown. Readings are illustrative values from the product's real alert formats.

## Music
120 BPM in A minor (beat = 0.5 s, 15 frames). Am–F–C–G, one chord per bar. A tension tick runs until the impact at 1.0 s, then the groove starts. Every cut lands on a beat.

## Storyboard (22 s = 44 beats)
| # | Time | Beats | Scene |
|---|---|---|---|
| 1 Hook | 0.0–3.0 | 0–6 | Indigo ground. Large genset twin. The temperature counts up from 36 °C and crosses the 40 °C limit at 1.0 s; the twin glows red and shakes, and the DANGER chip slams in. Text: "Machines warn you before they fail." |
| 2 Reveal | 3.0–6.0 | 6–12 | Card ground. Logo and **TwinLab** wordmark scale in. Line: "Predictive maintenance for Pakistani plants and SMEs." |
| 3 Fleet | 6.0–11.0 | 12–22 | Real Fleet dashboard (scaled to 0.84), tiles pop in one per beat. Caption: "Every machine, live, as a 3D twin. Worst first." |
| 4 Phone | 11.0–15.0 | 22–30 | Phone with the genset twin. The push notification drops in at 11.5; the Roman Urdu line follows at 12.5. Caption: "Trouble lands on the owner's phone. In English and Roman Urdu." |
| 5 TV | 15.0–18.0 | 30–36 | Real Floor view in a TV bezel. Caption: "The control-room TV. Readable from across the room." |
| 6 Outro | 18.0–22.0 | 36–44 | Logo, wordmark, "Flags failure before it happens.", "Non-invasive sensors · PKR-billed · by OmniteX". |

Transitions dip through the background: old content fades out over the 0.2 s before the cut, and new content fades in over the 0.3 s after it.
