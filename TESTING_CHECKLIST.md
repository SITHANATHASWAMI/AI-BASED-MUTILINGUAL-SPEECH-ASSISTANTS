# 🧪 VoxTel Global - Testing Checklist

## Task 15: Multilingual Speech Assistant - Comprehensive Testing

### 🎙️ 1. Speech Recognition (STT)

#### Web Speech API (Browser)
- [ ] Click microphone button (turns red when recording)
- [ ] Speak: "What is my current bill?"
- [ ] Verify transcription appears in real-time
- [ ] Check confidence score displayed (should be >85%)
- [ ] Verify waveform animation shows during recording
- [ ] Test stop button (early termination)

#### File Upload (Whisper)
- [ ] Click upload icon
- [ ] Select audio file (.mp3, .wav, .webm)
- [ ] Verify file processes correctly
- [ ] Check transcription accuracy
- [ ] Verify language detection from audio

**Languages to Test:**
- [ ] English: "Show me my bill details"
- [ ] Hindi: "मेरा बिल क्या है?"
- [ ] Tamil: "என் கட்டணம் எவ்வளவு?"
- [ ] Spanish: "¿Cuál es mi factura?"
- [ ] French: "Quel est mon compte?"

---

### 🌍 2. Language Detection

#### Auto-Detection
- [ ] Type mixed-language text: "Hello मैं help चाहता हूं"
- [ ] Verify correct language detected
- [ ] Check confidence score >90%
- [ ] Verify language badge displays correctly

#### Manual Selection
- [ ] Click language picker (🌐 7,923)
- [ ] Search for "Tamil"
- [ ] Select from results
- [ ] Verify UI updates to show selected language
- [ ] Check voice queries now process in Tamil

#### Browser Detection
- [ ] Clear localStorage
- [ ] Reload page
- [ ] Verify auto-detection from browser settings
- [ ] Check Accept-Language header parsing

**Edge Cases:**
- [ ] Very short text (1-2 words)
- [ ] Numbers only
- [ ] Emoji only
- [ ] Code-mixed (Hinglish, Tanglish)

---

### 🎯 3. Intent Classification

#### Single-Intent Queries
- [ ] "What is my bill?" → `BILL_INQUIRY`
- [ ] "I want to change my plan" → `PLAN_CHANGE`
- [ ] "My internet is not working" → `NETWORK_ISSUE`
- [ ] "I want to file a complaint" → `COMPLAINT`
- [ ] "Talk to a human" → `HUMAN_HANDOVER`

#### Ambiguous Queries
- [ ] "Help me" → Should show top 3 intents
- [ ] "Tell me about my account" → Should clarify intent
- [ ] "What can you do?" → `GENERAL_FAQ`

#### Confidence Verification
- [ ] Check intent confidence displayed
- [ ] Verify low confidence (<45%) triggers clarification
- [ ] Test threshold triggers handover decision

---

### 📚 4. RAG (Knowledge Retrieval)

#### Telecom Knowledge Base
- [ ] Query: "What 5G plans do you have?"
  - [ ] Verify relevant documents retrieved
  - [ ] Check top-3 sources displayed
  - [ ] Verify RAG score >80%

- [ ] Query: "How do I activate roaming?"
  - [ ] Check step-by-step instructions shown
  - [ ] Verify grounded response (no hallucination)

#### Customer Data Integration
- [ ] Query: "What is my outstanding balance?"
  - [ ] Verify retrieves from MySQL database
  - [ ] Check customer-specific data shown
  - [ ] Confirm account facts displayed correctly

- [ ] Query: "Show my recent complaints"
  - [ ] Verify complaint history retrieved
  - [ ] Check dates and status correct

#### No-Match Scenarios
- [ ] Query: "Tell me a joke"
  - [ ] Verify low RAG score (<30%)
  - [ ] Check fallback response provided
  - [ ] Confirm no incorrect information generated

---

### 🤖 5. LLM Response Generation

#### Gemini API
- [ ] Verify `GEMINI_API_KEY` configured
- [ ] Check `/api/health` shows `"gemini_configured": true`
- [ ] Query: "Explain my bill charges in detail"
  - [ ] Response is contextually relevant
  - [ ] Grounded in RAG documents
  - [ ] Natural conversational tone
  - [ ] No hallucinated facts

#### Native Language Responses
- [ ] Query in Hindi: "मेरा प्लान बदलें"
  - [ ] Response generated in Hindi
  - [ ] Grammar and syntax correct
  - [ ] Cultural context appropriate

- [ ] Query in Tamil: "என் பில் விவரங்கள்"
  - [ ] Response in Tamil
  - [ ] Script rendering correct (தமிழ் Unicode)

#### Response Quality
- [ ] Check English draft shown (for transparency)
- [ ] Verify translation from draft to native language
- [ ] Confirm response length appropriate (not too short/long)
- [ ] Check follow-up questions suggested

---

### 🔊 6. Speech Synthesis (TTS)

#### Edge-TTS (Primary)
- [ ] Response auto-plays after generation
- [ ] Audio quality is natural (not robotic)
- [ ] Voice matches selected language:
  - [ ] Hindi: `hi-IN-SwaraNeural`
  - [ ] Tamil: `ta-IN-PallaviNeural`
  - [ ] Telugu: `te-IN-ShrutiNeural`
- [ ] Playback controls work (play/pause/replay)
- [ ] Audio waveform shows during playback

#### Fallbacks
- [ ] Disable Edge-TTS (set `TTS_PROVIDER=gtts`)
- [ ] Verify gTTS fallback works
- [ ] Check browser Web Speech API as final fallback

#### Audio Player UI
- [ ] Waveform visualization displays
- [ ] Progress bar updates correctly
- [ ] Volume control works
- [ ] Download audio button functional

---

### 👤 7. Human-Agent Handover

#### Automatic Escalation
- [ ] Ask 3 consecutive unclear questions
  - [ ] Verify escalation score increases
  - [ ] Check handover triggered at >60%
  - [ ] Confirm ticket created

- [ ] Query: "This is frustrating, get me a manager"
  - [ ] Immediate handover triggered
  - [ ] High priority assigned
  - [ ] Reason: Explicit customer request

#### Manual Handover
- [ ] Click "Talk to Agent" button
  - [ ] Handover ticket created immediately
  - [ ] Ticket code displayed (HO-xxxxxx)
  - [ ] Conversation context transferred

#### Agent Console
- [ ] Open agent dashboard (Agents tab)
- [ ] Verify pending tickets shown
- [ ] Click ticket to view details
  - [ ] Full conversation transcript visible
  - [ ] Customer info displayed
  - [ ] Language and intent shown

#### Agent Reply
- [ ] Type reply in agent console
- [ ] Send message
- [ ] Verify appears in customer chat immediately
- [ ] Check "agent" badge shown on message
- [ ] Confirm customer can respond

---

### ⚡ 8. Real-Time Status Dashboard (NEW)

#### Metrics Display
- [ ] 6 metrics shown:
  1. [ ] STT (Speech Recognition) - 0-100%
  2. [ ] Language Confidence - 0-100%
  3. [ ] Intent Detection - 0-100%
  4. [ ] RAG Match - 0-100%
  5. [ ] Handover Risk - 0-100%
  6. [ ] Response Latency - milliseconds

#### Updates
- [ ] Send voice query
- [ ] Watch dashboard update in real-time
- [ ] Verify progress bars animate smoothly
- [ ] Check values match pipeline trace
- [ ] Confirm colors change based on score:
  - Green: >80%
  - Amber: 50-80%
  - Red: <50%

---

### 🌊 9. Animated Voice Waveform (NEW)

- [ ] Click microphone
- [ ] Verify 7-bar waveform appears
- [ ] Check bars pulse with voice amplitude
- [ ] Verify gradient colors (indigo → teal)
- [ ] Test animation stops when mic released
- [ ] Check smooth transitions

---

### 💬 10. Enhanced Message Bubbles (NEW)

#### User Messages
- [ ] Right-aligned
- [ ] Gradient background (indigo-violet)
- [ ] White text
- [ ] Slide-in animation
- [ ] Max width 75%

#### Assistant Messages
- [ ] Left-aligned
- [ ] White background with subtle border
- [ ] Black text
- [ ] Includes source attribution
- [ ] Audio player embedded

#### Agent Messages
- [ ] Left-aligned
- [ ] Gradient background (teal-emerald)
- [ ] White text
- [ ] "Agent" badge shown
- [ ] Distinct from AI messages

---

### ⌨️ 11. Typing Indicator (NEW)

- [ ] Send query
- [ ] Typing indicator appears immediately
- [ ] 3 dots bounce animation
- [ ] Text: "VoxTel AI is thinking..."
- [ ] Disappears when response ready
- [ ] No delay or flicker

---

### 📥 12. Conversation Export (NEW)

#### Modal Display
- [ ] Click "Export Conversation" button
- [ ] Modal opens with 3 format options
- [ ] Can select JSON/TXT/CSV
- [ ] Selected format highlights (blue border)
- [ ] Cancel button closes modal
- [ ] Escape key closes modal
- [ ] Backdrop click closes modal

#### File Download
- [ ] Select JSON
  - [ ] Downloads as `voxtel_conversation_YYYY-MM-DD.json`
  - [ ] Contains complete conversation array
  - [ ] All metadata included (timestamp, role, language, intent, confidence)
  - [ ] Valid JSON structure

- [ ] Select TXT
  - [ ] Downloads as `voxtel_conversation_YYYY-MM-DD.txt`
  - [ ] Human-readable format
  - [ ] Timestamps in locale format
  - [ ] Role labels (USER/ASSISTANT/AGENT)

- [ ] Select CSV
  - [ ] Downloads as `voxtel_conversation_YYYY-MM-DD.csv`
  - [ ] Opens correctly in Excel/Google Sheets
  - [ ] Headers: Timestamp,Role,Language,Intent,Confidence,Text
  - [ ] Special characters escaped properly

---

### 🎞️ 13. Voice History Carousel (NEW)

#### Display
- [ ] Recent conversations shown (up to 10)
- [ ] Horizontal scrollable
- [ ] Cards show:
  - [ ] Relative timestamp (5m ago, 1h ago)
  - [ ] Preview text (first message)
  - [ ] Language tag
  - [ ] Turn count
  - [ ] Intent tag

#### Interaction
- [ ] Scroll left/right with mouse drag
- [ ] Click card loads that session
- [ ] Hover effect (elevation + shadow)
- [ ] Touch gestures work on mobile
- [ ] Scrollbar visible and functional

---

### 🎯 14. Quick Actions Panel (NEW)

#### Actions
1. [ ] 💳 Check Bill
   - Click → auto-fills "What is my current bill amount and due date?"
   - Query sends immediately
   
2. [ ] 📱 5G Plans
   - Click → "Show me available 5G plans with unlimited data"
   
3. [ ] 🔧 Report Issue
   - Click → "I want to register a complaint about network issues"
   
4. [ ] 👤 Talk to Agent
   - Click → "I need to speak with a human customer service agent"

#### UI Behavior
- [ ] Hover elevates card with shadow
- [ ] Click has smooth transition
- [ ] Icons display correctly
- [ ] Responsive layout (2 columns on tablet, 1 on mobile)

---

### ♿ 15. Accessibility (NEW)

#### Keyboard Navigation
- [ ] Tab cycles through all interactive elements
- [ ] Focus indicators visible (3px indigo outline)
- [ ] Enter/Space activates buttons
- [ ] Escape closes modals/dialogs
- [ ] Arrow keys navigate carousels
- [ ] Tab order logical (top to bottom, left to right)

#### Screen Reader Support
- [ ] Enable screen reader (NVDA/JAWS/VoiceOver)
- [ ] All buttons have ARIA labels
- [ ] Form inputs have associated labels
- [ ] Live regions announce updates
- [ ] Role attributes correct (button, dialog, status, log)
- [ ] Alt text on images/icons

#### ARIA Attributes
- [ ] `aria-label` on icon-only buttons
- [ ] `aria-pressed` on toggle buttons (mic)
- [ ] `aria-live="polite"` on status updates
- [ ] `aria-expanded` on expandable sections
- [ ] `aria-hidden="true"` on decorative icons

#### Reduced Motion
- [ ] Enable reduced motion (OS accessibility settings)
- [ ] Animations minimized (<10ms duration)
- [ ] Functionality remains intact
- [ ] No motion sickness triggers

---

### 📱 16. Mobile Responsive Design (NEW)

#### Breakpoints

**Desktop (>768px):**
- [ ] 3-column status dashboard
- [ ] 4-column quick actions
- [ ] Side-by-side layouts
- [ ] Wide modals

**Tablet (480px-768px):**
- [ ] 2-column layouts
- [ ] Touch-friendly 44px buttons
- [ ] Collapsible nav
- [ ] Larger tap targets

**Mobile (<480px):**
- [ ] Single column layouts
- [ ] Full-width cards
- [ ] Hamburger menu
- [ ] Swipe gestures enabled

#### Touch Interactions
- [ ] Buttons min 44x44px
- [ ] Swipe to scroll carousel
- [ ] Pinch to zoom (images/maps)
- [ ] Long-press context menus
- [ ] No hover-dependent functionality

---

### 🎨 17. UI/UX Polish

#### Visual Design
- [ ] Glassmorphism effects visible (backdrop-filter blur)
- [ ] Gradient backgrounds smooth
- [ ] Border radius consistent (12-18px)
- [ ] Shadows appropriate (subtle elevation)
- [ ] Color contrast ratio >4.5:1 (WCAG AA)

#### Animations
- [ ] Slide-in (message bubbles)
- [ ] Pulse (mic recording, audio playback)
- [ ] Bounce (typing dots)
- [ ] Fade (modals, tooltips)
- [ ] Scale (button hover)
- [ ] No janky or laggy animations

#### Loading States
- [ ] Skeleton loaders for content
- [ ] Spinners for actions
- [ ] Progress bars for uploads
- [ ] Disabled states clear
- [ ] No blank screens during load

---

### 🚀 18. Performance

#### Page Load
- [ ] Initial load <3s
- [ ] CSS/JS compressed
- [ ] Images optimized
- [ ] Fonts preloaded
- [ ] No render-blocking resources

#### Voice Pipeline
- [ ] STT: <200ms
- [ ] Language detect: <100ms
- [ ] Intent classify: <150ms
- [ ] RAG retrieve: <250ms
- [ ] LLM response: <1500ms
- [ ] TTS synthesis: <500ms
- [ ] **Total: <2700ms** (target <3s)

#### Memory
- [ ] No memory leaks (check DevTools Memory tab)
- [ ] Conversation history capped at 50 turns
- [ ] Audio files cleaned up after playback
- [ ] Event listeners properly removed

---

### 🔒 19. Security

#### Authentication
- [ ] Passwords hashed (PBKDF2-SHA256)
- [ ] Session tokens secure (HTTP-only, secure flag)
- [ ] OAuth flow follows best practices
- [ ] No tokens in URLs or localStorage
- [ ] XSS protection enabled

#### Input Validation
- [ ] SQL injection prevented (parameterized queries)
- [ ] XSS filtered (input sanitization)
- [ ] CSRF tokens on forms
- [ ] Rate limiting on API endpoints
- [ ] File upload restrictions (size, type)

#### Secrets
- [ ] API keys in environment variables
- [ ] No hardcoded credentials
- [ ] `.env` in `.gitignore`
- [ ] Vercel environment variables set

---

### 🌐 20. Vercel Deployment

#### Configuration
- [ ] All environment variables set in Vercel dashboard:
  - [ ] `GEMINI_API_KEY`
  - [ ] `GEMINI_MODEL`
  - [ ] `GEMINI_CHAT_MODEL`
  - [ ] `GEMINI_TRANSLATION_ENABLED`
  - [ ] `TTS_PROVIDER`
  - [ ] `TTS_ENABLED`
  - [ ] `ALLOW_UNCONNECTED_DEMO`

#### Deployment
- [ ] `git push` triggers auto-deploy
- [ ] Build succeeds without errors
- [ ] No serverless function timeouts
- [ ] Logs accessible in Vercel dashboard

#### Production Testing
- [ ] Visit https://ai-based-mutilingual-speech-assista-three.vercel.app/
- [ ] Run all tests above on production URL
- [ ] Check `/api/health` returns healthy status
- [ ] Verify Gemini API key working
- [ ] Test from different devices/networks

---

## 📊 Testing Summary

### Critical Issues (Must Fix Before Demo)
- [ ] None found

### High Priority (Fix if Possible)
- [ ] List any issues found during testing

### Medium Priority (Nice to Have)
- [ ] List any issues found during testing

### Low Priority (Future Enhancement)
- [ ] List any issues found during testing

---

## ✅ Sign-Off

**Tested By:** ___________________  
**Date:** ___________________  
**Status:** ⬜ Ready for Demo | ⬜ Needs Fixes | ⬜ Not Ready

**Notes:**
_________________________________________________________________
_________________________________________________________________
_________________________________________________________________

---

## 🎯 Final Checklist Before Presentation

- [ ] All 6 core features working (STT, Language, Intent, RAG, LLM, TTS, Handover)
- [ ] All 10 enhanced features working (Dashboard, Waveform, Export, etc.)
- [ ] No console errors in DevTools
- [ ] Mobile responsive tested
- [ ] Accessibility verified (keyboard + screen reader)
- [ ] Performance <3s end-to-end
- [ ] Vercel deployment live and healthy
- [ ] Demo script prepared
- [ ] Screenshots captured
- [ ] Documentation complete

**Status: READY FOR PRESENTATION** ✅
