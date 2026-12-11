
#German translations for the columns because Valentin does not know Dutch!
''' #income relevant columns
AantalInkomensontvangers_76	Anzahl Einkommensbezieher
GemiddeldInkomenPerInkomensontvanger_77	Durchschnittseinkommen pro Einkommensbezieher
GemiddeldInkomenPerInwoner_78	Durchschnittseinkommen pro Einwohner
k_40PersonenMetLaagsteInkomen_79	40 % der Personen mit dem niedrigsten Einkommen
k_20PersonenMetHoogsteInkomen_80	20 % der Personen mit dem höchsten Einkommen
PersonenInArmoede_81	Personen in Armut
PersonenTot25BovenArmoedegrens_82	Personen bis 25 % über der Armutsgrenze
GemGestandaardiseerdInkomen_83	Durchschnittliches standardisiertes Einkommen
k_40HuishoudensMetLaagsteInkomen_84	40 % der Haushalte mit dem niedrigsten Einkommen
k_20HuishoudensMetHoogsteInkomen_85	20 % der Haushalte mit dem höchsten Einkommen
MediaanVermogenVanParticuliereHuish_86	Medianvermögen privater Haushalte
'''

#releavant columns for our use-case
income_cols = [
"ID", 
"WijkenEnBuurten",
"AantalInkomensontvangers_76",
"GemiddeldInkomenPerInkomensontvanger_77"	  ,
"GemiddeldInkomenPerInwoner_78"	  ,
"k_40PersonenMetLaagsteInkomen_79"	, 
"k_20PersonenMetHoogsteInkomen_80"	,
"PersonenTot25BovenArmoedegrens_82"	,
"GemGestandaardiseerdInkomen_83"	,
"k_40HuishoudensMetLaagsteInkomen_84"	,
"k_20HuishoudensMetHoogsteInkomen_85"	,
"MediaanVermogenVanParticuliereHuish_86"]


income_keywords = ["Inkomen",
"Inkomensontvanger",
"Gestandaardiseerd inkomen",
"Gemiddeld inkomen per inwoner",
"Laagste inkomen",
"Hoogste inkomen",
"Armoede",
"Armoedegrens",
"Vermogen",
"Uitkering"]