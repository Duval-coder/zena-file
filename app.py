import io
import json
import os
import re
import sqlite3
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request, send_file, session
try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args, **kwargs):
        return False
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-development-secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


GCE_SUBJECTS = {
    "O-Level": [
        "Accounting", "Biology", "Chemistry", "Commerce", "Economics",
        "English Language", "Literature in English", "Food and Nutrition", "French",
        "Special Bilingual Education French", "Geography", "Geology", "History",
        "Citizenship Education", "Human Biology", "Mathematics", "Additional Mathematics",
        "Physics", "Religious Studies", "Logic", "Computer Science"
    ],
    "A-Level": [
        "Accounting", "Biology", "Chemistry", "Economics", "English Language",
        "Literature in English", "Food Science and Nutrition", "French",
        "Special Bilingual Education French", "Geography", "Geology", "History",
        "Pure Mathematics with Mechanics", "Pure Mathematics with Statistics",
        "Further Mathematics", "Physics", "Religious Studies", "Philosophy",
        "Computer Science", "Information and Communication Technology"
    ]
}

def all_subjects():
    return [{"name": name, "level": level} for level, names in GCE_SUBJECTS.items() for name in names]

def unicode_math_text(text):
    """Turn common LaTeX/math markup into readable Unicode/plain text."""
    if not isinstance(text, str): return text
    import html
    t=html.unescape(text)
    t=re.sub(r'\\\((.*?)\\\)', r'\1', t, flags=re.S)
    t=re.sub(r'\\\[(.*?)\\\]', r'\1', t, flags=re.S)
    t=re.sub(r'\$\$(.*?)\$\$', r'\1', t, flags=re.S)
    t=re.sub(r'\$(.*?)\$', r'\1', t, flags=re.S)
    replacements={
        r'\\times':'×', r'\\cdot':'·', r'\\div':'÷', r'\\pm':'±',
        r'\\leq':'≤', r'\\le':'≤', r'\\geq':'≥', r'\\ge':'≥',
        r'\\neq':'≠', r'\\approx':'≈', r'\\sqrt':'√', r'\\pi':'π',
        r'\\theta':'θ', r'\\alpha':'α', r'\\beta':'β', r'\\gamma':'γ',
        r'\\Delta':'Δ', r'\\sum':'Σ', r'\\infty':'∞', r'\\rightarrow':'→',
        r'\\left':'', r'\\right':'', r'\\mathrm\{':'', r'\\text\{':'',
        r'\\frac\{([^{}]+)\}\{([^{}]+)\}':r'(\1)/(\2)',
    }
    for a,b in replacements.items(): t=re.sub(a,b,t)
    t=re.sub(r'\\(?:begin|end)\{[^}]+\}', '', t)
    t=re.sub(r'\\[a-zA-Z]+', '', t)
    t=t.replace('{','').replace('}','')
    supers={'0':'⁰','1':'¹','2':'²','3':'³','4':'⁴','5':'⁵','6':'⁶','7':'⁷','8':'⁸','9':'⁹','+':'⁺','-':'⁻','=':'⁼','(':'⁽',')':'⁾','n':'ⁿ','x':'ˣ'}
    def sup(m): return ''.join(supers.get(c,c) for c in m.group(1))
    t=re.sub(r'\^\{([^{}]+)\}', sup, t)
    t=re.sub(r'\^([0-9nxy])', lambda m:supers.get(m.group(1),m.group(1)), t)
    t=re.sub(r'_\{([^{}]+)\}', lambda m:m.group(1), t)
    t=re.sub(r'_([0-9])', r'\1', t)
    t=re.sub(r'\s+',' ',t).strip()
    return t

def clean_generated_content(text, subject):
    text=unicode_math_text(text)
    # Never allow Markdown fences or LaTeX delimiters into the online paper.
    text=re.sub(r'```(?:text|markdown|latex|json)?','',text,flags=re.I).replace('```','')
    text=text.replace('\\','')
    if subject.lower() == 'chemistry':
        # Chemistry must use formula text such as H₂SO₄, not LaTeX commands.
        for src,dst in {'H2O':'H₂O','CO2':'CO₂','O2':'O₂','H2':'H₂','N2':'N₂','CH4':'CH₄','NH3':'NH₃','HCl':'HCl','H2SO4':'H₂SO₄','NaOH':'NaOH','CaCO3':'CaCO₃'}.items():
            text=text.replace(src,dst)
    return text.strip()

PAPERS = [
    {"id": 1, "subject": "Mathematics", "level": "A-Level", "year": 2024, "paper": "Paper 1", "size": "1.8 MB", "accent": "mint", "source_url": "https://www.camgceb.org/"},
    {"id": 2, "subject": "English Language", "level": "O-Level", "year": 2023, "paper": "Paper 2", "size": "1.2 MB", "accent": "coral", "source_url": "https://www.camgceb.org/"},
    {"id": 3, "subject": "Physics", "level": "A-Level", "year": 2022, "paper": "Paper 3", "size": "2.4 MB", "accent": "yellow", "source_url": "https://www.camgceb.org/"},
    {"id": 4, "subject": "Biology", "level": "O-Level", "year": 2024, "paper": "Paper 1", "size": "2.1 MB", "accent": "blue", "source_url": "https://www.camgceb.org/"},
    {"id": 5, "subject": "Economics", "level": "A-Level", "year": 2021, "paper": "Paper 2", "size": "1.5 MB", "accent": "violet", "source_url": "https://www.camgceb.org/"},
]

QUIZ_BANK = {
    "Mathematics": [
        {"prompt": "If 3x + 7 = 22, what is the value of x?", "options": ["3", "5", "7", "9"], "answer": 1},
        {"prompt": "What is the value of 12 - 4 × 2?", "options": ["4", "8", "16", "20"], "answer": 0},
        {"prompt": "Solve: 2(x - 3) = 10.", "options": ["x = 4", "x = 5", "x = 6", "x = 8"], "answer": 2},
        {"prompt": "The gradient of a line is 3 and it passes through (1, 2). What is the equation of the line?", "options": ["y = 3x - 1", "y = 3x + 2", "y = x + 3", "y = 3x - 2"], "answer": 3},
        {"prompt": "What is the median of 3, 7, 8, 9, 12?", "options": ["7", "8", "9", "12"], "answer": 1},
        {"prompt": "Which of these is a prime number?", "options": ["21", "27", "29", "33"], "answer": 2},
        {"prompt": "Simplify: 3a + 2a - 5a.", "options": ["0", "a", "2a", "-a"], "answer": 0},
        {"prompt": "If a = 4 and b = 3, what is a² + b²?", "options": ["12", "25", "49", "7"], "answer": 1},
        {"prompt": "What is the area of a triangle with base 10 cm and height 6 cm?", "options": ["30 cm²", "60 cm²", "16 cm²", "36 cm²"], "answer": 0},
        {"prompt": "What is 15% of 200?", "options": ["10", "20", "25", "30"], "answer": 1},
        {"prompt": "A rectangle has length 8 cm and width 5 cm. What is its perimeter?", "options": ["13 cm", "26 cm", "40 cm", "80 cm"], "answer": 1},
        {"prompt": "Simplify: (x³ × x²).", "options": ["x⁵", "x⁶", "x", "x²"], "answer": 0},
        {"prompt": "What is the next term in the sequence: 2, 6, 12, 20, ...?", "options": ["24", "28", "30", "32"], "answer": 1},
        {"prompt": "Solve: x² = 49.", "options": ["x = 7 only", "x = -7 only", "x = ±7", "x = 49"], "answer": 2},
        {"prompt": "If y varies directly with x and y = 12 when x = 3, what is y when x = 5?", "options": ["15", "16", "18", "20"], "answer": 2},
        {"prompt": "What is the value of 5⁰?", "options": ["0", "1", "5", "10"], "answer": 1},
        {"prompt": "The decimal 0.75 is equivalent to which fraction?", "options": ["1/2", "3/4", "2/3", "4/5"], "answer": 1},
        {"prompt": "Which expression is equal to 2(3x + 4)?", "options": ["6x + 4", "3x + 8", "6x + 8", "5x + 6"], "answer": 2},
        {"prompt": "Find the HCF of 18 and 24.", "options": ["2", "3", "6", "12"], "answer": 2},
        {"prompt": "How many sides does a hexagon have?", "options": ["5", "6", "7", "8"], "answer": 1},
        {"prompt": "What is the square root of 81?", "options": ["7", "8", "9", "10"], "answer": 2},
        {"prompt": "Round 4.678 to 2 decimal places.", "options": ["4.67", "4.68", "4.70", "4.60"], "answer": 1},
        {"prompt": "If the probability of rain is 0.3, what is the probability that it will not rain?", "options": ["0.3", "0.7", "1.3", "0.03"], "answer": 1},
        {"prompt": "Factorise: x² - 9.", "options": ["(x - 3)(x + 3)", "(x - 9)(x + 1)", "(x - 3)²", "(x + 3)²"], "answer": 0},
        {"prompt": "What is the sum of the interior angles of a triangle?", "options": ["90°", "180°", "270°", "360°"], "answer": 1},
        {"prompt": "If a bus travels at 60 km/h for 2.5 hours, how far does it travel?", "options": ["120 km", "140 km", "150 km", "160 km"], "answer": 2},
        {"prompt": "What is the slope of the line y = 2x + 7?", "options": ["0", "2", "7", "-2"], "answer": 1},
        {"prompt": "Which is equivalent to 3/5?", "options": ["0.3", "0.5", "0.6", "0.8"], "answer": 2},
        {"prompt": "Solve: 4x - 9 = 15.", "options": ["x = 4", "x = 5", "x = 6", "x = 7"], "answer": 2},
        {"prompt": "What is the value of 7 × 8 ÷ 4?", "options": ["12", "14", "16", "18"], "answer": 1},
        {"prompt": "The mean of 5, 7, 9, 11, 13 is:", "options": ["7", "9", "10", "11"], "answer": 1},
    ],
    "Physics": [
        {"prompt": "Which unit is used to measure electrical resistance?", "options": ["Volt", "Watt", "Ohm", "Ampere"], "answer": 2},
        {"prompt": "What is the SI unit of force?", "options": ["Joule", "Newton", "Pascal", "Watt"], "answer": 1},
        {"prompt": "Which quantity is measured in joules?", "options": ["Power", "Energy", "Current", "Resistance"], "answer": 1},
        {"prompt": "What happens to the resistance of a metal wire as its temperature increases?", "options": ["It decreases", "It stays the same", "It increases", "It becomes zero"], "answer": 2},
        {"prompt": "A moving object has energy due to its motion. This is called:", "options": ["Potential energy", "Kinetic energy", "Thermal energy", "Chemical energy"], "answer": 1},
        {"prompt": "What is the speed of light in a vacuum?", "options": ["3 × 10^6 m/s", "3 × 10^8 m/s", "3 × 10^10 m/s", "3 × 10^12 m/s"], "answer": 1},
        {"prompt": "Which of these is a vector quantity?", "options": ["Speed", "Mass", "Force", "Time"], "answer": 2},
        {"prompt": "The formula for work done is:", "options": ["W = F × d", "W = F / d", "W = d / F", "W = m × g"], "answer": 0},
        {"prompt": "What is the frequency of a wave?", "options": ["Distance travelled per second", "Number of waves per second", "Maximum displacement", "Wave speed"], "answer": 1},
        {"prompt": "Which color of visible light has the shortest wavelength?", "options": ["Red", "Green", "Blue", "Yellow"], "answer": 2},
        {"prompt": "Which instrument measures current?", "options": ["Voltmeter", "Ammeter", "Thermometer", "Barometer"], "answer": 1},
        {"prompt": "What is the voltage across a resistor if current is 2 A and resistance is 6 Ω?", "options": ["3 V", "8 V", "12 V", "24 V"], "answer": 2},
        {"prompt": "Which state of matter has the most closely packed particles?", "options": ["Gas", "Liquid", "Solid", "Plasma"], "answer": 2},
        {"prompt": "A machine with efficiency 80% converts 100 J of input energy to how much useful energy?", "options": ["20 J", "80 J", "100 J", "120 J"], "answer": 1},
        {"prompt": "Which law states that every action has an equal and opposite reaction?", "options": ["Newton's first law", "Newton's second law", "Newton's third law", "Hooke's law"], "answer": 2},
        {"prompt": "What is the unit of pressure?", "options": ["Joule", "Watt", "Pascal", "Newton"], "answer": 2},
        {"prompt": "When a body is in equilibrium, the resultant force is:", "options": ["Maximum", "Minimum", "Zero", "Infinite"], "answer": 2},
        {"prompt": "Which electromagnetic wave is used for satellite communication?", "options": ["Infrared", "Microwaves", "X-rays", "Gamma rays"], "answer": 1},
        {"prompt": "If a force of 20 N acts on a mass of 5 kg, what is the acceleration?", "options": ["2 m/s²", "4 m/s²", "5 m/s²", "10 m/s²"], "answer": 1},
        {"prompt": "The period of a wave is:", "options": ["The distance between crests", "The time for one complete cycle", "The number of waves per second", "The maximum displacement"], "answer": 1},
        {"prompt": "Which type of energy is stored in a stretched spring?", "options": ["Kinetic energy", "Elastic potential energy", "Sound energy", "Nuclear energy"], "answer": 1},
        {"prompt": "What is the SI unit of power?", "options": ["Watt", "Volt", "Ohm", "Coulomb"], "answer": 0},
        {"prompt": "A 2 kg object at rest has momentum:", "options": ["0 kg·m/s", "2 kg·m/s", "4 kg·m/s", "10 kg·m/s"], "answer": 0},
        {"prompt": "Which material is a good electrical conductor?", "options": ["Wood", "Plastic", "Copper", "Glass"], "answer": 2},
        {"prompt": "What is the formula for density?", "options": ["Density = mass × volume", "Density = volume / mass", "Density = mass / volume", "Density = force / area"], "answer": 2},
        {"prompt": "The acceleration due to gravity on Earth is approximately:", "options": ["1.6 m/s²", "9.8 m/s²", "19.6 m/s²", "32 m/s²"], "answer": 1},
        {"prompt": "In a series circuit, current is:", "options": ["Shared across components", "Different in each branch", "The same through all components", "Always zero"], "answer": 2},
        {"prompt": "Which is not a renewable energy source?", "options": ["Solar", "Wind", "Coal", "Hydro"], "answer": 2},
        {"prompt": "What is the charge on an electron?", "options": ["+1 C", "-1 C", "+1.6 × 10^-19 C", "-1.6 × 10^-19 C"], "answer": 3},
        {"prompt": "Which gas is produced at the cathode during electrolysis of water?", "options": ["Oxygen", "Hydrogen", "Nitrogen", "Carbon dioxide"], "answer": 1},
        {"prompt": "The law of conservation of energy states that energy:", "options": ["Can be created", "Can be destroyed", "Changes form but total remains constant", "Is always wasted"], "answer": 2},
    ],
    "Biology": [
        {"prompt": "Which organelle is known as the powerhouse of the cell?", "options": ["Nucleus", "Mitochondrion", "Ribosome", "Vacuole"], "answer": 1},
        {"prompt": "What is the function of red blood cells?", "options": ["To clot blood", "To transport oxygen", "To fight disease", "To digest food"], "answer": 1},
        {"prompt": "Which process occurs in the chloroplasts of plant cells?", "options": ["Respiration", "Photosynthesis", "Digestion", "Transpiration"], "answer": 1},
        {"prompt": "What is the basic unit of life?", "options": ["Tissue", "Cell", "Organ", "Organism"], "answer": 1},
        {"prompt": "Which blood vessel carries blood away from the heart?", "options": ["Vein", "Capillary", "Artery", "Lymph vessel"], "answer": 2},
        {"prompt": "Which part of the plant absorbs water from the soil?", "options": ["Stem", "Leaf", "Root", "Flower"], "answer": 2},
        {"prompt": "The process by which water moves through a plant is called:", "options": ["Translocation", "Osmosis", "Transpiration", "Diffusion"], "answer": 2},
        {"prompt": "Which type of blood cell helps fight infections?", "options": ["Platelets", "Red blood cells", "White blood cells", "Plasma cells"], "answer": 2},
        {"prompt": "Which organ filters blood to form urine?", "options": ["Liver", "Kidney", "Lung", "Pancreas"], "answer": 1},
        {"prompt": "Which gas is needed for photosynthesis?", "options": ["Oxygen", "Nitrogen", "Carbon dioxide", "Hydrogen"], "answer": 2},
        {"prompt": "Which hormone controls blood sugar levels?", "options": ["Adrenaline", "Insulin", "Thyroxine", "Testosterone"], "answer": 1},
        {"prompt": "DNA is found mainly in the:", "options": ["Cell membrane", "Nucleus", "Cytoplasm", "Cell wall"], "answer": 1},
        {"prompt": "What is the main function of the large intestine?", "options": ["Digest starch", "Absorb water", "Produce bile", "Pump blood"], "answer": 1},
        {"prompt": "Which process produces energy in cells?", "options": ["Photosynthesis", "Respiration", "Osmosis", "Pollination"], "answer": 1},
        {"prompt": "What is the role of enzymes?", "options": ["Store energy", "Speed up reactions", "Build cell walls", "Transport oxygen"], "answer": 1},
        {"prompt": "Which structure controls what enters and leaves the cell?", "options": ["Cell wall", "Cell membrane", "Nucleus", "Vacuole"], "answer": 1},
        {"prompt": "The movement of water across a selectively permeable membrane is called:", "options": ["Diffusion", "Osmosis", "Active transport", "Evaporation"], "answer": 1},
        {"prompt": "Which blood component helps clot blood?", "options": ["Platelets", "Plasma", "White blood cells", "Red blood cells"], "answer": 0},
        {"prompt": "Which organ produces bile?", "options": ["Pancreas", "Liver", "Stomach", "Gall bladder"], "answer": 1},
        {"prompt": "Which process is required for gas exchange in the lungs?", "options": ["Osmosis", "Diffusion", "Photosynthesis", "Fermentation"], "answer": 1},
        {"prompt": "What is the function of xylem in plants?", "options": ["Transport sugars", "Transport water", "Absorb sunlight", "Store starch"], "answer": 1},
        {"prompt": "Which part of the cell contains genetic material?", "options": ["Cytoplasm", "Cell membrane", "Nucleus", "Ribosome"], "answer": 2},
        {"prompt": "What is the product of aerobic respiration?", "options": ["Glucose and oxygen", "Carbon dioxide and water", "Starch and chlorophyll", "Protein and fat"], "answer": 1},
        {"prompt": "Which disease is caused by a virus?", "options": ["Malaria", "Tuberculosis", "Influenza", "Cholera"], "answer": 2},
        {"prompt": "Which process results in the formation of pollen grains?", "options": ["Fertilization", "Meiosis", "Transpiration", "Pollination"], "answer": 1},
        {"prompt": "Which organelle is responsible for protein synthesis?", "options": ["Ribosome", "Lysosome", "Golgi body", "Chloroplast"], "answer": 0},
        {"prompt": "What is the main function of the nervous system?", "options": ["To transport nutrients", "To carry messages around the body", "To make hormones", "To digest food"], "answer": 1},
        {"prompt": "Which vitamin is made in the skin when exposed to sunlight?", "options": ["Vitamin A", "Vitamin C", "Vitamin D", "Vitamin K"], "answer": 2},
        {"prompt": "Which process allows plants to make food using sunlight?", "options": ["Respiration", "Photosynthesis", "Fermentation", "Pollination"], "answer": 1},
        {"prompt": "What is the name of the fluid that carries blood cells?", "options": ["Lymph", "Plasma", "Urine", "Bile"], "answer": 1},
        {"prompt": "Which organ pumps blood around the body?", "options": ["Liver", "Lung", "Heart", "Brain"], "answer": 2},
    ],
    "Chemistry": [
        {"prompt": "What is the atomic number of oxygen?", "options": ["6", "7", "8", "16"], "answer": 2},
        {"prompt": "Which particle has a positive charge?", "options": ["Electron", "Neutron", "Proton", "Photon"], "answer": 2},
        {"prompt": "What is the formula for water?", "options": ["H₂O", "CO₂", "NaCl", "O₂"], "answer": 0},
        {"prompt": "Which gas turns limewater milky?", "options": ["Oxygen", "Hydrogen", "Carbon dioxide", "Nitrogen"], "answer": 2},
        {"prompt": "What is the pH of a neutral solution?", "options": ["0", "5", "7", "14"], "answer": 2},
        {"prompt": "Which element is most abundant in the atmosphere?", "options": ["Oxygen", "Nitrogen", "Carbon dioxide", "Argon"], "answer": 1},
        {"prompt": "What is the symbol for sodium?", "options": ["So", "S", "Na", "Sd"], "answer": 2},
        {"prompt": "Which process separates a liquid from a dissolved solid?", "options": ["Filtration", "Evaporation", "Distillation", "Decanting"], "answer": 1},
        {"prompt": "What type of bond is formed when electrons are shared?", "options": ["Ionic bond", "Metallic bond", "Covalent bond", "Hydrogen bond"], "answer": 2},
        {"prompt": "Which acid is present in lemon juice?", "options": ["Hydrochloric acid", "Citric acid", "Sulfuric acid", "Ethanoic acid"], "answer": 1},
        {"prompt": "What is the chemical formula of sodium chloride?", "options": ["NaCl", "Na₂Cl", "NaCl₂", "Na₂CO₃"], "answer": 0},
        {"prompt": "The process of a solid changing directly to gas is called:", "options": ["Melting", "Condensation", "Sublimation", "Freezing"], "answer": 2},
        {"prompt": "Which metal reacts vigorously with water?", "options": ["Iron", "Copper", "Potassium", "Gold"], "answer": 2},
        {"prompt": "What is the correct name for HCl?", "options": ["Hydrogen chloride", "Chloric acid", "Hydrochloric acid", "Chlorine oxide"], "answer": 2},
        {"prompt": "Which gas supports combustion?", "options": ["Carbon dioxide", "Hydrogen", "Oxygen", "Nitrogen"], "answer": 2},
        {"prompt": "What is the relative mass of a proton?", "options": ["0", "1", "-1", "2"], "answer": 1},
        {"prompt": "Which state has the largest intermolecular distances?", "options": ["Solid", "Liquid", "Gas", "Plasma"], "answer": 2},
        {"prompt": "Which of these is an alkali?", "options": ["Sulfuric acid", "Sodium hydroxide", "Ethanol", "Salt"], "answer": 1},
        {"prompt": "What is the product of magnesium + oxygen?", "options": ["MgO", "MgCl₂", "MgOH", "MgCO₃"], "answer": 0},
        {"prompt": "In the periodic table, elements are arranged in order of:", "options": ["Atomic mass", "Mass number", "Atomic number", "Density"], "answer": 2},
        {"prompt": "Which is a base?", "options": ["HCl", "NaOH", "CO₂", "H₂SO₄"], "answer": 1},
        {"prompt": "What is the formula for carbon dioxide?", "options": ["CO", "CO₂", "C₂O", "CH₄"], "answer": 1},
        {"prompt": "Which process removes dissolved salts from seawater?", "options": ["Fractional distillation", "Crystallization", "Desalination", "Combustion"], "answer": 2},
        {"prompt": "Why does magnesium ribbon burn more brightly in oxygen than in air?", "options": ["Air is colder", "Oxygen is more concentrated", "Air has no oxygen", "Magnesium is insoluble"], "answer": 1},
        {"prompt": "Which statement about acids is correct?", "options": ["They taste sweet", "They turn blue litmus red", "They are slippery", "They feel dry"], "answer": 1},
        {"prompt": "What is the chemical symbol for iron?", "options": ["Ir", "Fe", "In", "I"], "answer": 1},
        {"prompt": "Which gas is produced when an acid reacts with a metal carbonate?", "options": ["Oxygen", "Nitrogen", "Carbon dioxide", "Hydrogen"], "answer": 2},
        {"prompt": "Which process converts liquid water to steam?", "options": ["Freezing", "Condensation", "Evaporation", "Sublimation"], "answer": 2},
        {"prompt": "What is an isotope?", "options": ["Same atomic number, different mass number", "Same mass number, different atomic number", "Same element, same mass", "Same atom, different charge"], "answer": 0},
        {"prompt": "Which compound is an example of an ionic compound?", "options": ["Water", "Methane", "Sodium chloride", "Oxygen"], "answer": 2},
        {"prompt": "The valency of oxygen is:", "options": ["1", "2", "3", "4"], "answer": 1},
    ],
    "English Language": [
        {"prompt": "Choose the correct sentence.", "options": ["She don't know the answer.", "She doesn't know the answer.", "She doesn't knows the answer.", "She not know the answer."], "answer": 1},
        {"prompt": "Which word is a synonym of 'happy'?", "options": ["Sad", "Joyful", "Angry", "Tired"], "answer": 1},
        {"prompt": "Identify the noun in the sentence: 'The dog barked loudly.'", "options": ["barked", "loudly", "dog", "the"], "answer": 2},
        {"prompt": "Choose the correct spelling.", "options": ["Recieve", "Receive", "Receve", "Recive"], "answer": 1},
        {"prompt": "What is the antonym of 'ancient'?", "options": ["Old", "Modern", "Large", "Slow"], "answer": 1},
        {"prompt": "Which sentence is in the passive voice?", "options": ["The teacher praised the students.", "The students were praised by the teacher.", "The students praise the teacher.", "The teacher is praising the students."], "answer": 1},
        {"prompt": "Which word is an adjective?", "options": ["quickly", "quick", "run", "runner"], "answer": 1},
        {"prompt": "Which punctuation mark is used to end a question?", "options": ["Period", "Comma", "Question mark", "Colon"], "answer": 2},
        {"prompt": "Choose the correct form: 'I ___ to school every day.'", "options": ["goes", "went", "go", "going"], "answer": 2},
        {"prompt": "What type of word is 'beautiful'?", "options": ["Verb", "Noun", "Adjective", "Adverb"], "answer": 2},
        {"prompt": "Which sentence uses the correct apostrophe?", "options": ["The boys toy is broken.", "The boy's toy is broken.", "The boys' toy is broken.", "The boys toy's is broken."], "answer": 1},
        {"prompt": "Choose the best meaning of 'brisk'.", "options": ["Slow", "Active and energetic", "Weak", "Old"], "answer": 1},
        {"prompt": "Which is a compound sentence?", "options": ["I like tea.", "Although I was tired, I continued.", "I like tea and coffee.", "Because it rained, we stayed inside."], "answer": 2},
        {"prompt": "Identify the verb in: 'They are studying for the exam.'", "options": ["They", "are studying", "exam", "for"], "answer": 1},
        {"prompt": "What is the plural of 'child'?", "options": ["Childs", "Children", "Childrens", "Childes"], "answer": 1},
        {"prompt": "Which is the correct comparative form of 'good'?", "options": ["Gooder", "Better", "Best", "More good"], "answer": 1},
        {"prompt": "Choose the sentence with correct punctuation.", "options": ["Before we left, we checked the doors.", "Before we left we checked, the doors.", "Before, we left we checked the doors.", "Before we left we checked the doors"], "answer": 0},
        {"prompt": "Which is an adverb?", "options": ["Beautiful", "Quickly", "Chair", "Book"], "answer": 1},
        {"prompt": "Identify the subject in: 'The children played outside.'", "options": ["played", "outside", "children", "the"], "answer": 2},
        {"prompt": "Which sentence is grammatically correct?", "options": ["He have finished his work.", "He has finished his work.", "He is finish his work.", "He finisheds his work."], "answer": 1},
        {"prompt": "Choose the synonym of 'difficult'.", "options": ["Easy", "Hard", "Simple", "Small"], "answer": 1},
        {"prompt": "What is the past tense of 'write'?", "options": ["writed", "wrote", "written", "write"], "answer": 1},
        {"prompt": "Which is a proper noun?", "options": ["mountain", "river", "Accra", "book"], "answer": 2},
        {"prompt": "Choose the correct sentence.", "options": ["We was late for class.", "We were late for class.", "We been late for class.", "We is late for class."], "answer": 1},
        {"prompt": "What is the opposite of 'expand'?", "options": ["Grow", "Shrink", "Build", "Extend"], "answer": 1},
        {"prompt": "Which word completes the sentence: 'She is ___ than her sister.'", "options": ["tall", "taller", "tallest", "tallness"], "answer": 1},
        {"prompt": "What is the function of a conjunction?", "options": ["To name a person", "To join words or ideas", "To describe a noun", "To show emotion"], "answer": 1},
        {"prompt": "Choose the correct form: 'Neither of the boys ___ here.'", "options": ["are", "is", "were", "be"], "answer": 1},
        {"prompt": "Which sentence uses the article correctly?", "options": ["an hour", "a university", "a honest man", "an apple"], "answer": 3},
        {"prompt": "What is the meaning of 'courage'?", "options": ["Fear", "Bravery", "Confusion", "Silence"], "answer": 1},
        {"prompt": "Which word is a preposition?", "options": ["under", "happy", "quickly", "table"], "answer": 0},
    ],
}


def build_quiz_questions():
    questions = []
    for subject, items in QUIZ_BANK.items():
        # Keep exactly 30 ready-to-use questions per subject.
        for item in items[:30]:
            questions.append({
                "subject": subject,
                "prompt": item["prompt"],
                "options": item["options"],
                "answer": item["answer"],
            })
    for index, question in enumerate(questions, start=1):
        question["id"] = index
    return questions


QUIZ_QUESTIONS = build_quiz_questions()
GENERATED_QUIZZES = {}


def get_db():
    """Use MySQL when configured, with a local SQLite fallback for first-run usability."""
    mysql_url = os.getenv("MYSQL_HOST")
    if mysql_url:
        try:
            import mysql.connector
            return mysql.connector.connect(
                host=mysql_url,
                port=int(os.getenv("MYSQL_PORT", "3306")),
                user=os.getenv("MYSQL_USER", "root"),
                password=os.getenv("MYSQL_PASSWORD", ""),
                database=os.getenv("MYSQL_DATABASE", "gce_revision_hub"),
            )
        except Exception:
            pass
    connection = sqlite3.connect("gce_revision_hub.db")
    connection.row_factory = sqlite3.Row
    return connection


def init_local_db():
    connection = sqlite3.connect("gce_revision_hub.db")
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS app_users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, level TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paper_history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, paper_id INTEGER NOT NULL, subject TEXT NOT NULL, year INTEGER NOT NULL, status TEXT NOT NULL, score INTEGER, worked_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS study_groups (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, created_by INTEGER NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS group_members (group_id INTEGER NOT NULL, user_id INTEGER NOT NULL, UNIQUE(group_id, user_id));
        CREATE TABLE IF NOT EXISTS group_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL, user_id INTEGER NOT NULL, user_name TEXT NOT NULL, body TEXT NOT NULL, sent_at TEXT NOT NULL);
    """)
    for statement in ("ALTER TABLE study_groups ADD COLUMN locked INTEGER NOT NULL DEFAULT 0",):
        try:
            connection.execute(statement)
        except sqlite3.OperationalError:
            pass
    connection.commit()
    connection.close()


init_local_db()


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    connection = sqlite3.connect("gce_revision_hub.db")
    user = connection.execute("SELECT id, name, email, level FROM app_users WHERE id = ?", (user_id,)).fetchone()
    connection.close()
    return {"id": user[0], "name": user[1], "email": user[2], "level": user[3]} if user else None


def require_user():
    user = current_user()
    return user, (jsonify({"error": "Please log in first."}), 401) if not user else None


def normalize_language(language="en"):
    language_name = str(language or "en").strip().lower()
    return "fr" if language_name.startswith("fr") else "en"


def format_tutor_response(answer, language="en"):
    text = (answer or "").strip()
    if not text:
        return local_tutor_answer("", language)
    readable = re.sub(r"[ \t]+", " ", text)
    readable = re.sub(r"\n{3,}", "\n\n", readable).strip()
    if len(readable) <= 900:
        return readable
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", readable.replace("\n", " "))
    concise = " ".join(parts[:6]).strip()
    if len(concise) > 900:
        concise = concise[:900].rsplit(" ", 1)[0].strip() + "..."
    return concise


def local_tutor_answer(question, language="en"):
    language = normalize_language(language)
    if language == "fr":
        return ("1. Identifie la demande.\n2. Note les informations utiles.\n3. Résous étape par étape.\n"
                "Pour une explication complète, ajoute MISTRAL_API_KEY dans ton fichier .env.")
    return ("1. Identify the task.\n2. List the key facts.\n3. Solve step by step.\n"
            "For a fuller explanation, add MISTRAL_API_KEY to your .env file.")


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/login/register.html")
def auth_page():
    return render_template("login/register.html")


@app.get("/library")
def library_page():
    return render_template("library.html")


@app.get("/practice")
def practice_page():
    return render_template("practice.html")


@app.get("/planner")
def planner_page():
    return render_template("planner.html")


@app.get("/groups")
def groups_page():
    return render_template("groups.html")


@app.get("/api/me")
def me():
    return jsonify({"user": current_user()})


@app.post("/api/auth/register")
def register():
    payload = request.get_json(silent=True) or {}
    name, email, password = payload.get("name", "").strip(), payload.get("email", "").strip().lower(), payload.get("password", "")
    if not name or "@" not in email or len(password) < 6:
        return jsonify({"error": "Enter a name, valid email, and password of at least 6 characters."}), 400
    connection = sqlite3.connect("gce_revision_hub.db")
    try:
        cursor = connection.execute("INSERT INTO app_users (name, email, password_hash, level, created_at) VALUES (?, ?, ?, ?, ?)", (name, email, generate_password_hash(password), payload.get("level", "A-Level"), datetime.now(timezone.utc).isoformat()))
        connection.commit()
    except sqlite3.IntegrityError:
        connection.close()
        return jsonify({"error": "That email is already registered."}), 409
    session["user_id"] = cursor.lastrowid
    connection.close()
    return jsonify({"user": current_user()}), 201


@app.post("/api/auth/login")
def login():
    payload = request.get_json(silent=True) or {}
    connection = sqlite3.connect("gce_revision_hub.db")
    user = connection.execute("SELECT id, password_hash FROM app_users WHERE email = ?", (payload.get("email", "").strip().lower(),)).fetchone()
    connection.close()
    if not user or not check_password_hash(user[1], payload.get("password", "")):
        return jsonify({"error": "Email or password is incorrect."}), 401
    session["user_id"] = user[0]
    return jsonify({"user": current_user()})


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/mistral")
def mistral_page():
    return render_template("mistral.html")

@app.get("/api/subjects")
def subjects_api():
    return jsonify(GCE_SUBJECTS)

@app.get("/api/papers")
def papers():
    query = request.args.get("q", "").lower().strip()
    level = request.args.get("level", "all")
    results = [paper for paper in PAPERS if (not query or query in paper["subject"].lower()) and (level == "all" or paper["level"] == level)]
    return jsonify(results)


@app.get("/api/quiz")
def quiz():
    """Return quiz questions without exposing the correct answers."""
    subject = request.args.get("subject", "").strip()
    try:
        count = max(1, min(int(request.args.get("count", "30")), 30))
    except ValueError:
        count = 30

    questions = QUIZ_QUESTIONS
    if subject:
        questions = [q for q in questions if q["subject"].lower() == subject.lower()]
    if len(questions) < count:
        generated = generate_quiz_items(subject or "Mathematics", request.args.get("level", "A-Level"), count)
        if generated:
            token=os.urandom(16).hex()
            GENERATED_QUIZZES[token]=generated
            return jsonify({"questions":[{key:value for key,value in q.items() if key!="answer"} for q in generated[:count]],"token":token,"source":"mistral"})
    return jsonify({"questions":[{key: value for key, value in question.items() if key != "answer"} for question in questions[:count]],"token":None,"source":"bank"})


@app.get("/api/quiz/subjects")
def quiz_subjects():
    return jsonify([
        {"name": subject, "count": len([q for q in QUIZ_QUESTIONS if q["subject"] == subject])}
        for subject in QUIZ_BANK
    ])


@app.post("/api/quiz/submit")
def submit_quiz():
    payload=request.get_json(silent=True) or {}
    answers=payload.get("answers",payload)
    token=payload.get("token") if isinstance(payload,dict) else None
    selected_questions=[]
    if token and token in GENERATED_QUIZZES:
        selected_questions=GENERATED_QUIZZES.pop(token)
    else:
        submitted_ids={int(key) for key in answers.keys() if str(key).isdigit()}
        selected_questions=[q for q in QUIZ_QUESTIONS if q["id"] in submitted_ids]
    score=sum(1 for q in selected_questions if answers.get(str(q["id"]))==q["answer"] or answers.get(q["id"])==q["answer"])
    total=len(selected_questions)
    user=current_user()
    if user:
        connection=sqlite3.connect("gce_revision_hub.db")
        connection.execute("INSERT INTO paper_history (user_id, paper_id, subject, year, status, score, worked_at) VALUES (?, ?, ?, ?, ?, ?, ?)",(user["id"],0,"Quiz",datetime.now().year,"completed",score,datetime.now(timezone.utc).isoformat()))
        connection.commit(); connection.close()
    return jsonify({"score":score,"total":total,"percentage":round(score/total*100) if total else 0})


def generate_quiz_items(subject, level, count=30):
    api_key=os.getenv("MISTRAL_API_KEY","").strip()
    if not api_key: return []
    prompt=f"""Create {count} original multiple-choice revision questions for Cameroon GCE {level} {subject}.
Return ONLY valid JSON array. Each item: prompt (string), options (exactly 4 strings), answer (integer 0-3).
For Mathematics and mathematical parts of Physics: use ONLY plain Unicode mathematics such as x², √, ×, ÷, ≤, ≥, π. NEVER use LaTeX, dollar signs, backslash commands, Markdown or code fences.
For Chemistry: use ONLY normal chemical formulas with Unicode subscripts where useful, such as H₂O, CO₂, H₂SO₄, NaOH. NEVER use LaTeX.
For every other subject: use normal readable text, NEVER LaTeX.
Questions must be curriculum-appropriate, varied, and original; never claim they are official past-paper questions."""
    try:
        import requests
        r=requests.post("https://api.mistral.ai/v1/chat/completions",headers={"Authorization":f"Bearer {api_key}","Content-Type":"application/json"},json={"model":os.getenv("MISTRAL_MODEL","mistral-small-latest").strip(),"messages":[{"role":"system","content":"You are a careful Cameroon GCE revision question writer. Return only valid JSON."},{"role":"user","content":prompt}],"temperature":0.35,"max_tokens":12000},timeout=60)
        if not r.ok: return []
        content=r.json().get("choices",[{}])[0].get("message",{}).get("content","").strip()
        content=re.sub(r'^```(?:json)?\s*|\s*```$','',content,flags=re.I)
        raw=json.loads(content)
        out=[]
        for item in raw:
            opts=item.get("options",[]); ans=item.get("answer")
            if isinstance(item.get("prompt"),str) and isinstance(opts,list) and len(opts)==4 and all(isinstance(x,str) for x in opts) and isinstance(ans,int) and 0<=ans<4:
                out.append({"id":f"generated-{subject}-{len(out)+1}","subject":subject,"prompt":clean_generated_content(item["prompt"],subject),"options":[clean_generated_content(x,subject) for x in opts],"answer":ans})
            if len(out)>=count: break
        return out if len(out)>=count else []
    except Exception as exc:
        app.logger.warning("Generated quiz failed: %s",exc)
        return []

@app.post("/api/quiz/generate")
def generate_quiz():
    payload=request.get_json(silent=True) or {}
    subject=payload.get("subject","Mathematics")
    level=payload.get("level","A-Level")
    count=max(1,min(int(payload.get("count",5)),30))
    items=generate_quiz_items(subject,level,count)
    if not items:
        return jsonify({"error":"Mistral could not generate the requested questions. Add MISTRAL_API_KEY to .env and check your model/internet connection."}),502
    return jsonify([{k:v for k,v in item.items() if k!="answer"} for item in items])


@app.post("/api/papers/<int:paper_id>/history")
def record_paper(paper_id):
    user, error = require_user()
    if error:
        return error
    paper = next((item for item in PAPERS if item["id"] == paper_id), None)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    connection = sqlite3.connect("gce_revision_hub.db")
    connection.execute("INSERT INTO paper_history (user_id, paper_id, subject, year, status, score, worked_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (user["id"], paper_id, paper["subject"], paper["year"], request.get_json(silent=True).get("status", "in progress"), request.get_json(silent=True).get("score"), datetime.now(timezone.utc).isoformat()))
    connection.commit()
    connection.close()
    return jsonify({"ok": True})


@app.get("/api/history")
def history():
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    rows = connection.execute("SELECT subject, year, status, score, worked_at FROM paper_history WHERE user_id = ? ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    connection.close()
    return jsonify([{"subject": row[0], "year": row[1], "status": row[2], "score": row[3], "worked_at": row[4]} for row in rows])


@app.post("/api/papers/generate")
def generate_paper():
    payload=request.get_json(silent=True) or {}
    subject=payload.get("subject","Mathematics"); year=payload.get("year",datetime.now().year); level=payload.get("level","A-Level")
    prompt=f"""Create an original {level} Cameroon GCE-style {subject} practice paper inspired by the {year} syllabus. Include clear sections, marks, questions and concise answer guidance.
STRICT FORMAT RULE: NO LATEX AT ALL. Do not use dollar-delimited math, backslash-delimited math, LaTeX fractions, LaTeX commands, or Markdown math.
For mathematics and mathematical physics, write pure readable Unicode/plain equations, e.g. x² + 2x + 1 = 0, v = u + at, F = ma, √25 = 5.
For chemistry, use ONLY normal chemical formulas such as H₂O, CO₂, H₂SO₄, NaOH, CaCO₃. No LaTeX.
For all subjects, return clean text suitable for direct display in an online exam paper."""
    api_key=os.getenv("MISTRAL_API_KEY","").strip()
    if api_key:
        try:
            import requests
            r=requests.post("https://api.mistral.ai/v1/chat/completions",headers={"Authorization":f"Bearer {api_key}","Content-Type":"application/json"},json={"model":os.getenv("MISTRAL_MODEL","mistral-small-latest").strip(),"messages":[{"role":"system","content":"You create original educational practice papers. Never claim generated questions are official. NEVER output LaTeX."},{"role":"user","content":prompt}],"temperature":0.35,"max_tokens":10000},timeout=60)
            if not r.ok:
                detail=r.json().get("message") if r.headers.get("content-type","").startswith("application/json") else r.text[:500]
                return jsonify({"error":f"Mistral API error ({r.status_code}).","detail":detail}),502
            content=r.json().get("choices",[{}])[0].get("message",{}).get("content","")
            return jsonify({"title":f"{year} {subject} AI practice paper","content":clean_generated_content(content,subject),"source":"mistral"})
        except Exception as exc:
            app.logger.warning("Mistral paper request failed: %s",exc)
            return jsonify({"error":"Mistral could not generate the paper. Check the API key, model, and internet connection.","detail":str(exc)}),502
    return jsonify({"title":f"{year} {subject} starter practice paper","source":"starter generator","content":clean_generated_content(f"Original practice paper for {level} {subject}.\n\n1. Define one key concept from {subject}. (4 marks)\n2. Explain one important application of the concept. (6 marks)\n3. Answer a structured problem and show every step. (10 marks)\n4. Compare two related ideas. (8 marks)\n5. Give a short conclusion and check your answer. (7 marks)\n\nThis is AI-generated practice, not an official examination paper.",subject)})


@app.get("/api/groups")
def groups():
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    rows = connection.execute("SELECT g.id, g.name, g.code, g.created_by, g.locked, COUNT(m.user_id) FROM study_groups g LEFT JOIN group_members m ON m.group_id = g.id WHERE g.created_by = ? OR g.id IN (SELECT group_id FROM group_members WHERE user_id = ?) GROUP BY g.id", (user["id"], user["id"])).fetchall()
    connection.close()
    return jsonify([{"id": row[0], "name": row[1], "code": row[2], "creator": row[3] == user["id"], "locked": bool(row[4]), "members": row[5]} for row in rows])


@app.post("/api/groups")
def create_group():
    user, error = require_user()
    if error:
        return error
    name = (request.get_json(silent=True) or {}).get("name", "").strip()
    if not name:
        return jsonify({"error": "Give your study group a name."}), 400
    code = f"GCE-{os.urandom(3).hex().upper()}"
    connection = sqlite3.connect("gce_revision_hub.db")
    cursor = connection.execute("INSERT INTO study_groups (name, code, created_by, created_at) VALUES (?, ?, ?, ?)", (name, code, user["id"], datetime.now(timezone.utc).isoformat()))
    connection.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)", (cursor.lastrowid, user["id"]))
    connection.commit()
    connection.close()
    return jsonify({"id": cursor.lastrowid, "name": name, "code": code, "members": 1}), 201


@app.post("/api/groups/<int:group_id>/members")
def add_group_member(group_id):
    user, error = require_user()
    if error:
        return error
    username = (request.get_json(silent=True) or {}).get("username", "").strip()
    connection = sqlite3.connect("gce_revision_hub.db")
    allowed = connection.execute("SELECT id FROM study_groups WHERE id = ? AND (created_by = ? OR id IN (SELECT group_id FROM group_members WHERE user_id = ?))", (group_id, user["id"], user["id"])).fetchone()
    member = connection.execute("SELECT id, name FROM app_users WHERE lower(name) = lower(?)", (username,)).fetchone()
    if not allowed:
        connection.close()
        return jsonify({"error": "You must belong to this group."}), 403
    if not member:
        connection.close()
        return jsonify({"error": "No registered student has that username."}), 404
    connection.execute("INSERT OR IGNORE INTO group_members (group_id, user_id) VALUES (?, ?)", (group_id, member[0]))
    connection.commit()
    connection.close()
    return jsonify({"ok": True, "name": member[1]})


@app.delete("/api/groups/<int:group_id>/members")
def remove_group_member(group_id):
    user, error = require_user()
    if error:
        return error
    username = (request.get_json(silent=True) or {}).get("username", "").strip()
    connection = sqlite3.connect("gce_revision_hub.db")
    owner = connection.execute("SELECT created_by FROM study_groups WHERE id = ?", (group_id,)).fetchone()
    member = connection.execute("SELECT id, name FROM app_users WHERE lower(name) = lower(?)", (username,)).fetchone()
    if not owner or owner[0] != user["id"]:
        connection.close()
        return jsonify({"error": "Only the group creator can remove members."}), 403
    if not member:
        connection.close()
        return jsonify({"error": "No registered student has that username."}), 404
    connection.execute("DELETE FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, member[0]))
    connection.commit()
    connection.close()
    return jsonify({"ok": True, "name": member[1]})


@app.delete("/api/groups/<int:group_id>")
def delete_group(group_id):
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    owner = connection.execute("SELECT created_by FROM study_groups WHERE id = ?", (group_id,)).fetchone()
    if not owner or owner[0] != user["id"]:
        connection.close()
        return jsonify({"error": "Only the group creator can delete this group."}), 403
    connection.execute("DELETE FROM group_messages WHERE group_id = ?", (group_id,))
    connection.execute("DELETE FROM group_members WHERE group_id = ?", (group_id,))
    connection.execute("DELETE FROM study_groups WHERE id = ?", (group_id,))
    connection.commit()
    connection.close()
    return jsonify({"ok": True})


@app.patch("/api/groups/<int:group_id>")
def update_group(group_id):
    user, error = require_user()
    if error:
        return error
    payload = request.get_json(silent=True) or {}
    connection = sqlite3.connect("gce_revision_hub.db")
    group = connection.execute("SELECT created_by FROM study_groups WHERE id = ? AND (created_by = ? OR id IN (SELECT group_id FROM group_members WHERE user_id = ?))", (group_id, user["id"], user["id"])).fetchone()
    if not group:
        connection.close()
        return jsonify({"error": "You must belong to this group."}), 403
    if "locked" in payload and group[0] != user["id"]:
        connection.close()
        return jsonify({"error": "Only the group creator can lock chat."}), 403
    updates, values = [], []
    if "name" in payload and payload["name"].strip():
        updates += ["name = ?"]
        values += [payload["name"].strip()]
    if "locked" in payload:
        updates += ["locked = ?"]
        values += [1 if payload["locked"] else 0]
    if updates:
        connection.execute(f"UPDATE study_groups SET {', '.join(updates)} WHERE id = ?", (*values, group_id))
        connection.commit()
    connection.close()
    return jsonify({"ok": True})


@app.delete("/api/groups/<int:group_id>/membership")
def leave_group(group_id):
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    connection.execute("DELETE FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, user["id"]))
    connection.commit()
    connection.close()
    return jsonify({"ok": True})


@app.post("/api/groups/join")
def join_group():
    user, error = require_user()
    if error:
        return error
    code = (request.get_json(silent=True) or {}).get("code", "").strip().upper()
    connection = sqlite3.connect("gce_revision_hub.db")
    group = connection.execute("SELECT id, name FROM study_groups WHERE code = ?", (code,)).fetchone()
    if not group:
        connection.close()
        return jsonify({"error": "That group code was not found."}), 404
    connection.execute("INSERT OR IGNORE INTO group_members (group_id, user_id) VALUES (?, ?)", (group[0], user["id"]))
    connection.commit()
    connection.close()
    return jsonify({"id": group[0], "name": group[1]})


@app.get("/api/groups/<int:group_id>/messages")
def messages(group_id):
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    rows = connection.execute("SELECT id, user_id, user_name, body, sent_at FROM group_messages WHERE group_id = ? ORDER BY id DESC LIMIT 50", (group_id,)).fetchall()
    connection.close()
    return jsonify([{"id": row[0], "name": row[2], "body": row[3], "sent_at": row[4], "mine": row[1] == user["id"]} for row in reversed(rows)])


@app.post("/api/groups/<int:group_id>/messages")
def send_message(group_id):
    user, error = require_user()
    if error:
        return error
    body = (request.get_json(silent=True) or {}).get("body", "").strip()
    if not body:
        return jsonify({"error": "Write a message first."}), 400
    connection = sqlite3.connect("gce_revision_hub.db")
    group = connection.execute("SELECT locked FROM study_groups WHERE id = ? AND (created_by = ? OR id IN (SELECT group_id FROM group_members WHERE user_id = ?))", (group_id, user["id"], user["id"])).fetchone()
    if not group:
        connection.close()
        return jsonify({"error": "You are not a member of this group."}), 403
    if group[0]:
        connection.close()
        return jsonify({"error": "Chat is locked by the group creator."}), 423
    connection.execute("INSERT INTO group_messages (group_id, user_id, user_name, body, sent_at) VALUES (?, ?, ?, ?, ?)", (group_id, user["id"], user["name"], body, datetime.now(timezone.utc).isoformat()))
    connection.commit()
    connection.close()
    return jsonify({"ok": True})


@app.patch("/api/groups/<int:group_id>/messages/<int:message_id>")
def edit_message(group_id, message_id):
    user, error = require_user()
    if error:
        return error
    body = (request.get_json(silent=True) or {}).get("body", "").strip()
    connection = sqlite3.connect("gce_revision_hub.db")
    result = connection.execute("UPDATE group_messages SET body = ? WHERE id = ? AND group_id = ? AND user_id = ?", (body, message_id, group_id, user["id"]))
    connection.commit()
    connection.close()
    return jsonify({"ok": True}) if body and result.rowcount else (jsonify({"error": "You can only edit your own messages."}), 403)


@app.delete("/api/groups/<int:group_id>/messages/<int:message_id>")
def delete_message(group_id, message_id):
    user, error = require_user()
    if error:
        return error
    connection = sqlite3.connect("gce_revision_hub.db")
    result = connection.execute("DELETE FROM group_messages WHERE id = ? AND group_id = ? AND user_id = ?", (message_id, group_id, user["id"]))
    connection.commit()
    connection.close()
    return jsonify({"ok": True}) if result.rowcount else (jsonify({"error": "You can only delete your own messages."}), 403)


@app.post("/api/tutor")
def tutor():
    payload = request.get_json(silent=True) or {}
    question = payload.get("question", "").strip()
    language = normalize_language(payload.get("language", "en"))
    if not question:
        return jsonify({"error": "Please enter a question first."}), 400

    api_key = os.getenv("MISTRAL_API_KEY", "").strip()
    if not api_key:
        return jsonify({"answer": local_tutor_answer(question, language), "source": "starter tutor", "notice": "Mistral is not configured. Add MISTRAL_API_KEY to .env"})
    if api_key:
        try:
            import requests
            language_label = "French" if language == "fr" else "English"
            response = requests.post(
                "https://api.mistral.ai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": os.getenv("MISTRAL_MODEL", "mistral-small-latest"), "messages": [
                    {"role": "system", "content": f"You are a patient GCE revision tutor. Answer in {language_label}. Use exactly 3 numbered points: '1. Key idea', '2. Steps', '3. Check'. Keep it brief, clear, and under 120 words. Use plain text equations and short explanations."},
                    {"role": "user", "content": question},
                ]},
                timeout=25,
            )
            if not response.ok:
                try:
                    detail = response.json().get("message") or response.json().get("error")
                except Exception:
                    detail = response.text[:500]
                return jsonify({
                    "error": f"Mistral API error ({response.status_code}).",
                    "detail": detail,
                }), 502
            body = response.json()
            answer = body.get("choices", [{}])[0].get("message", {}).get("content")
            if not answer:
                return jsonify({"error": "Mistral returned an empty answer."}), 502
            return jsonify({"answer": format_tutor_response(answer, language), "source": "mistral"})
        except ImportError:
            return jsonify({"error": "Mistral is configured, but the requests package is missing. Run setup.ps1 or install requests."}), 503
        except requests.RequestException as error:
            app.logger.warning("Mistral request failed: %s", error)
            return jsonify({"error": "Mistral could not answer. Check the key, model name, and internet connection.", "detail": str(error)}), 502
    return jsonify({"answer": local_tutor_answer(question, language), "source": "starter tutor"})


@app.get("/api/papers/<int:paper_id>/download")
def download_paper(paper_id):
    paper = next((item for item in PAPERS if item["id"] == paper_id), None)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    content = (f"GCE REVISION HUB\n{paper['level']} | {paper['subject']} | {paper['year']} | {paper['paper']}\n\n"
               "Offline study copy placeholder. Replace this file with a permitted, attributed paper in production.\n")
    filename = f"{paper['year']}-{paper['subject'].lower().replace(' ', '-')}-{paper['paper'].lower().replace(' ', '-')}.txt"
    return send_file(io.BytesIO(content.encode("utf-8")), as_attachment=True, download_name=filename, mimetype="text/plain")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "time": datetime.utcnow().isoformat()})


if __name__ == "__main__":
    app.run(debug=True, port=int(os.getenv("PORT", "5000")))
