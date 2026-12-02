"""Words for the app: greetings, Ayat, Ahadith, quotes and the puppy's reminders.

Translations of the Ayat and Ahadith are plain-English renderings of the meaning; the reference is given with each one.
"""
import random

# ---------------------------------------------------------------------------------------------- Bismillah
BISMILLAH = "بِسْمِ ٱللَّٰهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ"
BISMILLAH_LIGATURE = "﷽"
BISMILLAH_EN = "In the name of Allah, the Most Gracious, the Most Merciful"

# ---------------------------------------------------------------------------------------------- Ayat  (arabic, english, reference)
AYAT = [
    ("فَإِنَّ مَعَ الْعُسْرِ يُسْرًا ۝ إِنَّ مَعَ الْعُسْرِ يُسْرًا",
     "So surely with hardship comes ease. Surely, with hardship comes ease.", "Surah Ash-Sharh 94:5–6"),
    ("لَا يُكَلِّفُ اللَّهُ نَفْسًا إِلَّا وُسْعَهَا",
     "Allah does not burden a soul beyond what it can bear.", "Surah Al-Baqarah 2:286"),
    ("أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ",
     "Truly, it is in the remembrance of Allah that hearts find rest.", "Surah Ar-Ra'd 13:28"),
    ("لَا تَقْنَطُوا مِن رَّحْمَةِ اللَّهِ",
     "Do not lose hope in the mercy of Allah.", "Surah Az-Zumar 39:53"),
    ("وَمَن يَتَوَكَّلْ عَلَى اللَّهِ فَهُوَ حَسْبُهُ",
     "And whoever puts their trust in Allah, He is enough for them.", "Surah At-Talaq 65:3"),
    ("فَاذْكُرُونِي أَذْكُرْكُمْ",
     "So remember Me; I will remember you.", "Surah Al-Baqarah 2:152"),
    ("وَلَا تَهِنُوا وَلَا تَحْزَنُوا وَأَنتُمُ الْأَعْلَوْنَ إِن كُنتُم مُّؤْمِنِينَ",
     "Do not lose heart and do not grieve, for you will be uppermost if you are believers.", "Surah Aal-Imran 3:139"),
    ("اسْتَعِينُوا بِالصَّبْرِ وَالصَّلَاةِ ۚ إِنَّ اللَّهَ مَعَ الصَّابِرِينَ",
     "Seek help through patience and prayer. Indeed, Allah is with the patient.", "Surah Al-Baqarah 2:153"),
    ("وَقُل رَّبِّ زِدْنِي عِلْمًا",
     "And say: My Lord, increase me in knowledge.", "Surah Ta-Ha 20:114"),
    ("لَا تَحْزَنْ إِنَّ اللَّهَ مَعَنَا",
     "Do not grieve; indeed, Allah is with us.", "Surah At-Tawbah 9:40"),
    ("وَلَا تَيْأَسُوا مِن رَّوْحِ اللَّهِ",
     "And never despair of relief from Allah.", "Surah Yusuf 12:87"),
    ("وَإِذَا سَأَلَكَ عِبَادِي عَنِّي فَإِنِّي قَرِيبٌ ۖ أُجِيبُ دَعْوَةَ الدَّاعِ إِذَا دَعَانِ",
     "When My servants ask you about Me — I am near. I answer the call of the one who calls upon Me.", "Surah Al-Baqarah 2:186"),
    ("وَقَالَ رَبُّكُمُ ادْعُونِي أَسْتَجِبْ لَكُمْ",
     "Your Lord has said: Call upon Me, and I will respond to you.", "Surah Ghafir 40:60"),
    ("لَئِن شَكَرْتُمْ لَأَزِيدَنَّكُمْ",
     "If you are grateful, I will surely give you more.", "Surah Ibrahim 14:7"),
    ("وَأَن لَّيْسَ لِلْإِنسَانِ إِلَّا مَا سَعَىٰ",
     "And that a person gets nothing except what they strive for.", "Surah An-Najm 53:39"),
    ("وَلَسَوْفَ يُعْطِيكَ رَبُّكَ فَتَرْضَىٰ",
     "And your Lord is going to give you, and you will be pleased.", "Surah Ad-Duha 93:5"),
    ("وَعَسَىٰ أَن تَكْرَهُوا شَيْئًا وَهُوَ خَيْرٌ لَّكُمْ",
     "Perhaps you dislike something while it is good for you.", "Surah Al-Baqarah 2:216"),
    ("فَإِذَا عَزَمْتَ فَتَوَكَّلْ عَلَى اللَّهِ",
     "And once you have made a decision, put your trust in Allah.", "Surah Aal-Imran 3:159"),
    ("وَاصْبِرْ فَإِنَّ اللَّهَ لَا يُضِيعُ أَجْرَ الْمُحْسِنِينَ",
     "And be patient, for Allah never lets the reward of those who do good go to waste.", "Surah Hud 11:115"),
    ("وَنَحْنُ أَقْرَبُ إِلَيْهِ مِنْ حَبْلِ الْوَرِيدِ",
     "And We are closer to him than his jugular vein.", "Surah Qaf 50:16"),
    ("إِنَّ اللَّهَ لَا يُغَيِّرُ مَا بِقَوْمٍ حَتَّىٰ يُغَيِّرُوا مَا بِأَنفُسِهِمْ",
     "Allah does not change the condition of a people until they change what is within themselves.", "Surah Ar-Ra'd 13:11"),
    ("وَهُوَ مَعَكُمْ أَيْنَ مَا كُنتُمْ",
     "And He is with you wherever you are.", "Surah Al-Hadid 57:4"),
    ("رَبِّ اشْرَحْ لِي صَدْرِي ۝ وَيَسِّرْ لِي أَمْرِي",
     "My Lord, open my heart for me, and make my task easy for me.", "Surah Ta-Ha 20:25–26"),
    ("حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ",
     "Allah is sufficient for us, and He is the best Disposer of affairs.", "Surah Aal-Imran 3:173"),
    ("رَبَّنَا آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الْآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ",
     "Our Lord, give us good in this world and good in the Hereafter, and protect us from the punishment of the Fire.",
     "Surah Al-Baqarah 2:201"),
    ("فَبِأَيِّ آلَاءِ رَبِّكُمَا تُكَذِّبَانِ",
     "So which of the favours of your Lord would you deny?", "Surah Ar-Rahman 55:13"),
    ("وَمَن يَتَّقِ اللَّهَ يَجْعَل لَّهُ مَخْرَجًا ۝ وَيَرْزُقْهُ مِنْ حَيْثُ لَا يَحْتَسِبُ",
     "Whoever is mindful of Allah, He will make a way out for them and provide for them from where they never expected.",
     "Surah At-Talaq 65:2–3"),
    ("سَيَجْعَلُ اللَّهُ بَعْدَ عُسْرٍ يُسْرًا",
     "Allah will bring about ease after hardship.", "Surah At-Talaq 65:7"),
    ("وَاللَّهُ يُحِبُّ الْمُحْسِنِينَ",
     "And Allah loves those who do good.", "Surah Aal-Imran 3:134"),
    ("إِنَّ رَحْمَتَ اللَّهِ قَرِيبٌ مِّنَ الْمُحْسِنِينَ",
     "Indeed, the mercy of Allah is near to those who do good.", "Surah Al-A'raf 7:56"),
    ("وَاللَّهُ خَيْرُ الرَّازِقِينَ",
     "And Allah is the best of providers.", "Surah Al-Jumu'ah 62:11"),
    ("إِنَّ الْحَسَنَاتِ يُذْهِبْنَ السَّيِّئَاتِ",
     "Indeed, good deeds wipe away bad deeds.", "Surah Hud 11:114"),
    ("وَمَا تَوْفِيقِي إِلَّا بِاللَّهِ",
     "And my success comes only through Allah.", "Surah Hud 11:88"),
    ("وَقُولُوا لِلنَّاسِ حُسْنًا",
     "And speak kindly to people.", "Surah Al-Baqarah 2:83"),
    ("لَّا إِلَٰهَ إِلَّا أَنتَ سُبْحَانَكَ إِنِّي كُنتُ مِنَ الظَّالِمِينَ",
     "There is no god but You; glory be to You. Indeed, I have been among the wrongdoers.", "Surah Al-Anbiya 21:87"),
    ("رَّبِّ ارْحَمْهُمَا كَمَا رَبَّيَانِي صَغِيرًا",
     "My Lord, have mercy on them both, as they raised me when I was small.", "Surah Al-Isra 17:24"),
    ("إِنَّ اللَّهَ يُحِبُّ الْمُتَوَكِّلِينَ",
     "Indeed, Allah loves those who put their trust in Him.", "Surah Aal-Imran 3:159"),
    ("وَاصْبِرْ وَمَا صَبْرُكَ إِلَّا بِاللَّهِ",
     "And be patient — your patience is only through Allah.", "Surah An-Nahl 16:127"),
    ("فَاصْبِرْ صَبْرًا جَمِيلًا",
     "So be patient, with a beautiful patience.", "Surah Al-Ma'arij 70:5"),
    ("وَتَعَاوَنُوا عَلَى الْبِرِّ وَالتَّقْوَىٰ",
     "And help one another in goodness and righteousness.", "Surah Al-Ma'idah 5:2"),
    ("وَالَّذِينَ جَاهَدُوا فِينَا لَنَهْدِيَنَّهُمْ سُبُلَنَا",
     "And those who strive for Us — We will surely guide them to Our ways.", "Surah Al-'Ankabut 29:69"),
    ("يُرِيدُ اللَّهُ بِكُمُ الْيُسْرَ وَلَا يُرِيدُ بِكُمُ الْعُسْرَ",
     "Allah wants ease for you and does not want hardship for you.", "Surah Al-Baqarah 2:185"),
    ("وَرَحْمَتِي وَسِعَتْ كُلَّ شَيْءٍ",
     "And My mercy embraces all things.", "Surah Al-A'raf 7:156"),
    ("اللَّهُ لَطِيفٌ بِعِبَادِهِ",
     "Allah is Gentle and Kind to His servants.", "Surah Ash-Shura 42:19"),
    ("وَهُوَ الْغَفُورُ الْوَدُودُ",
     "And He is the Most Forgiving, the Most Loving.", "Surah Al-Buruj 85:14"),
    ("أَلَيْسَ اللَّهُ بِكَافٍ عَبْدَهُ",
     "Is Allah not sufficient for His servant?", "Surah Az-Zumar 39:36"),
    ("وَكُلُوا وَاشْرَبُوا وَلَا تُسْرِفُوا",
     "Eat and drink, but do not be excessive.", "Surah Al-A'raf 7:31"),
    ("مَا وَدَّعَكَ رَبُّكَ وَمَا قَلَىٰ",
     "Your Lord has not left you, nor is He displeased with you.", "Surah Ad-Duha 93:3"),
    ("وَلَلْآخِرَةُ خَيْرٌ لَّكَ مِنَ الْأُولَىٰ",
     "And what is to come is better for you than what has gone by.", "Surah Ad-Duha 93:4"),
]

# ---------------------------------------------------------------------------------------------- Ahadith  (arabic or "", english, source)
AHADITH = [
    ("إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ",
     "Actions are judged by intentions, and everyone will have what they intended.", "Sahih al-Bukhari 1"),
    ("", "The strong one is not the one who overpowers others; the strong one is the one who controls himself when angry.",
     "Sahih al-Bukhari 6114"),
    ("تَبَسُّمُكَ فِي وَجْهِ أَخِيكَ لَكَ صَدَقَةٌ",
     "Your smile in the face of your brother is charity.", "Jami' at-Tirmidhi 1956"),
    ("", "The deeds most beloved to Allah are those done consistently, even if they are small.", "Sahih al-Bukhari 6464"),
    ("", "Whoever believes in Allah and the Last Day, let them speak good or stay silent.", "Sahih al-Bukhari 6018"),
    ("", "None of you truly believes until he loves for his brother what he loves for himself.", "Sahih al-Bukhari 13"),
    ("يَسِّرُوا وَلَا تُعَسِّرُوا، وَبَشِّرُوا وَلَا تُنَفِّرُوا",
     "Make things easy, not difficult; give good news and do not drive people away.", "Sahih al-Bukhari 69"),
    ("", "Allah is Gentle and loves gentleness in every matter.", "Sahih al-Bukhari 6927"),
    ("", "How wonderful is the affair of the believer — all of it is good. In ease they are grateful, and that is good for "
         "them; in hardship they are patient, and that is good for them.", "Sahih Muslim 2999"),
    ("", "Make the most of five before five: youth before old age, health before sickness, wealth before poverty, free time "
         "before busyness, and life before death.", "Al-Mustadrak al-Hakim 7846"),
    ("", "If you relied on Allah as He truly deserves, He would provide for you as He provides for the birds: they leave "
         "hungry in the morning and return full in the evening.", "Jami' at-Tirmidhi 2344"),
    ("", "Allah does not look at your appearance or your wealth, but He looks at your hearts and your deeds.",
     "Sahih Muslim 2564"),
    ("", "The best of you are those who are best to their families.", "Jami' at-Tirmidhi 3895"),
    ("", "Whoever does not thank people has not thanked Allah.", "Sunan Abi Dawud 4811"),
    ("", "Allah loves that when one of you does a piece of work, you do it with excellence.", "Shu'ab al-Iman, al-Bayhaqi"),
    ("", "No tiredness, illness, worry, grief or hurt befalls a Muslim — not even the prick of a thorn — except that Allah "
         "removes some of their sins because of it.", "Sahih al-Bukhari 5641"),
    ("", "The strong believer is better and more beloved to Allah than the weak believer, and there is good in both. Strive "
         "for what benefits you, seek Allah's help, and do not give up.", "Sahih Muslim 2664"),
    ("", "Whoever takes a path seeking knowledge, Allah makes easy for them a path to Paradise.", "Sahih Muslim 2699"),
    ("", "Allah keeps helping His servant as long as the servant keeps helping his brother.", "Sahih Muslim 2699"),
    ("", "Gentleness is not in anything except that it beautifies it, and it is not taken from anything except that it "
         "spoils it.", "Sahih Muslim 2594"),
    ("", "Do not look down on any good deed, even meeting your brother with a cheerful face.", "Sahih Muslim 2626"),
    ("إِنَّ الدِّينَ يُسْرٌ", "Indeed, the religion is ease.", "Sahih al-Bukhari 39"),
    ("", "Two blessings that many people lose out on: good health and free time.", "Sahih al-Bukhari 6412"),
    ("اعْقِلْهَا وَتَوَكَّلْ", "Tie your camel, and then put your trust in Allah.", "Jami' at-Tirmidhi 2517"),
    ("", "The best of you are those who learn the Quran and teach it.", "Sahih al-Bukhari 5027"),
    ("الْكَلِمَةُ الطَّيِّبَةُ صَدَقَةٌ", "A kind word is charity.", "Sahih al-Bukhari 2989"),
    ("", "Whoever does not show mercy will not be shown mercy.", "Sahih al-Bukhari 5997"),
    ("الطُّهُورُ شَطْرُ الْإِيمَانِ", "Purity is half of faith.", "Sahih Muslim 223"),
    ("", "When Allah completed creation, He wrote: My mercy prevails over My anger.", "Sahih al-Bukhari 3194"),
    ("كُلُّ مَعْرُوفٍ صَدَقَةٌ", "Every act of kindness is charity.", "Sahih al-Bukhari 6021"),
    ("", "The most complete of believers in faith are those with the best character.", "Sunan Abi Dawud 4682"),
    ("", "Be mindful of Allah and He will protect you. Be mindful of Allah and you will find Him before you.",
     "Jami' at-Tirmidhi 2516"),
    ("", "Know that victory comes with patience, relief comes with distress, and with hardship comes ease.",
     "Musnad Ahmad 2803"),
    ("لَا تَغْضَبْ", "Do not become angry.", "Sahih al-Bukhari 6116"),
    ("", "Leave what makes you doubt for what does not make you doubt.", "Jami' at-Tirmidhi 2518"),
    ("", "Part of the beauty of a person's Islam is leaving what does not concern them.", "Jami' at-Tirmidhi 2317"),
    ("", "No one fills a vessel worse than the stomach. A third for food, a third for drink, and a third for breath.",
     "Jami' at-Tirmidhi 2380"),
    ("", "Whoever relieves a believer of a hardship of this world, Allah will relieve them of a hardship on the Day of "
         "Resurrection.", "Sahih Muslim 2699"),
    ("", "The upper hand is better than the lower hand — the one who gives is better than the one who takes.",
     "Sahih al-Bukhari 1429"),
    ("", "Spread the greeting of peace, feed others, and pray at night while people sleep — you will enter Paradise in "
         "peace.", "Jami' at-Tirmidhi 2485"),
    ("", "A believer to another believer is like a building — each part holds up the other.", "Sahih al-Bukhari 481"),
    ("إِنَّ اللَّهَ جَمِيلٌ يُحِبُّ الْجَمَالَ", "Indeed, Allah is Beautiful and loves beauty.", "Sahih Muslim 91"),
    ("", "The prayer a Muslim makes for his brother in his absence is answered.", "Sahih Muslim 2733"),
    ("", "Two words are light on the tongue, heavy on the Scale and beloved to the Most Merciful: SubhanAllahi wa "
         "bihamdihi, SubhanAllahil-'Azim.", "Sahih al-Bukhari 6406"),
    ("", "Richness is not having many possessions; true richness is the richness of the soul.", "Sahih al-Bukhari 6446"),
    ("", "Look at those below you and not at those above you — it is more fitting, so that you do not belittle Allah's "
         "favours upon you.", "Sahih Muslim 2963"),
    ("", "Whoever guides someone to goodness will have a reward like the one who does it.", "Sahih Muslim 1893"),
    ("", "Whoever says SubhanAllahi wa bihamdihi a hundred times in a day, his sins are wiped away even if they were like "
         "the foam of the sea.", "Sahih al-Bukhari 6405"),
]

# ---------------------------------------------------------------------------------------------- quotes  (text, tag)
_MOTIVATION = """Small steps every day still add up to a long way.
Done is better than perfect — but checked is better than done.
You don't need to see the whole staircase. Just take the next step.
Progress, not perfection.
Every expert was once a beginner who refused to quit.
Discipline is choosing what you want most over what you want now.
The best time to start was yesterday. The next best time is right now.
Hard days are the best because that's when champions are made.
A calm mind solves more problems than a busy one.
Your future self is watching. Make them proud.
Consistency beats intensity, every single time.
Focus on the step in front of you, not the whole mountain.
Doubt kills more dreams than failure ever will.
You are allowed to be a masterpiece and a work in progress at the same time.
Great things are built one honest row at a time.
Be the person who makes the room better just by walking in.
Courage doesn't always roar. Sometimes it's the quiet voice saying 'try again tomorrow'.
What you do today can improve all your tomorrows.
Start where you are. Use what you have. Do what you can.
Don't count the days — make the days count.
Fall seven times, stand up eight.
Excellence is not an act, it's a habit.
The comeback is always stronger than the setback.
Stars can't shine without darkness.
It always seems impossible until it's done.
Be stubborn about your goals and flexible about your methods.
Work hard in silence. Let the results do the talking.
A river cuts through rock not by power but by persistence.
Little by little, a little becomes a lot.
Believe you can and you're already halfway there.
You were given this day for a reason. Use it well.
Make it simple, but significant.
Kindness is a strength, not a weakness.
Gratitude turns what we have into enough.
Your only competition is who you were yesterday.
Quiet the mind and the soul will speak.
Do it with intention, or don't do it at all.
Don't wait for opportunity. Create it.
Dream big. Start small. Act now.
One good decision can change the whole day.
When you feel like quitting, remember why you started.
Patience is not waiting — it's how you behave while waiting.
Turn the 'I wish' into 'I will'.
Excellence is in the details. So is the bug.
Mistakes are proof that you are trying.
Hustle with a heart. Work with a smile.
Shine like the whole universe is yours.
The harder the climb, the better the view.
Be proud of how far you've come, and hungry for how far you can go.
Trust the process. Then double-check the process.
Every day may not be good, but there's something good in every day.
Peace begins with a smile.
Let your work speak, and let your character sing.
You've survived 100% of your hard days so far. Strong record.
Keep going. Every row you check is a row someone else doesn't have to worry about.
A sharp mind and a soft heart — the best combination.
Sometimes the smallest step in the right direction is the biggest step of your life.
Do what is right, not what is easy.
Bloom where you are planted.
Your attitude decides your altitude.
Grow through what you go through.
The secret of getting ahead is getting started.
Be so good they can't ignore you.
What's meant for you will find you — but it helps to be working when it arrives.
Hope is the heartbeat of the soul. Keep it beating.
Light tomorrow with today.
Be patient with yourself. Nothing in nature blooms all year.
Make today so awesome that yesterday gets jealous.
Clear data, clear mind, clear conscience.
Strive for progress and pray for barakah.
Effort is yours, results are with Allah — so give your best and relax.
A good day starts with a good intention.
Be a lighthouse, not a storm.
Ordinary effort, done daily, creates extraordinary results.
Don't compare your chapter 1 to someone else's chapter 20.
Rest if you must, but don't quit.
Be the energy you want to attract.
Hard work beats talent when talent doesn't work hard.
Your potential is endless. So is the coffee, apparently.
Sometimes later becomes never. Do it now.
Good things take time. Great things take a little longer.
Make your heart the most beautiful thing about you.
If it doesn't challenge you, it won't change you.
Strength grows in the moments you think you can't go on but you keep going anyway.
Be humble when you win and graceful when you learn.
Today's accomplishments were yesterday's impossibilities.
The best view comes after the hardest climb.
Be the reason someone believes in the goodness of people.
Success is the sum of small efforts repeated day in and day out.
Act as if what you do makes a difference. It does.
You can't pour from an empty cup — take care of yourself first.
The world needs your light. Don't dim it.
Think big, check small, finish strong.
Smart work today saves hard work tomorrow.
A smile is the shortest distance between two people.
Choose progress over excuses.
You are stronger than you think and braver than you believe.
Every sunrise is an invitation to begin again.
Character is what you do when no one is checking the spreadsheet."""

_SMILE = """Excel didn't crash today. Count your blessings.
Spreadsheets: where 'quick check' means two hours and three cups of tea.
I'm not saying you're brilliant… but your formulas are.
Coffee: because adulting is hard and Mondays are harder.
Today's mood: CTRL + S, every five seconds.
Behind every great report is someone who pressed Undo forty times.
My favourite exercise is a cross between a lunge and a crunch. I call it lunch.
I tried to be normal once. Worst two minutes of my life.
If at first you don't succeed, call it version 1.0.
Some days you're the pivot table. Some days you're the #N/A.
I put the 'pro' in procrastination — but not today.
Life is short. Smile while you still have teeth.
Running on chai and good intentions.
Keep calm and VLOOKUP on.
The data is clean. For now. Don't jinx it.
I don't need a hair stylist, my pillow gives me a new hairstyle every morning.
Be like a computer: when someone's rude, just ignore them and restart.
There is no 'I' in team, but there is one in 'Excel is fine, I promise'.
Nap time is a state of mind. Unfortunately, so is the deadline.
Remember: even the fastest WiFi buffers sometimes.
I'm on a seafood diet. I see food, and I eat it — after this check finishes.
My brain has too many tabs open. At least this app only has two.
Merge cells? Never heard of her.
Today I will be productive. Right after this cup of tea.
Plot twist: the problem was a trailing space all along.
If you think nobody cares about you, try missing a couple of payments.
Life update: currently holding it all together with one bobby pin and a formula.
The early bird gets the worm. The second mouse gets the cheese. Choose wisely.
I asked the spreadsheet for a date. It returned 45,000-something.
You're doing great. Even your keyboard thinks so.
Some people have it all together. The rest of us have Ctrl + Z.
Patience is what you have when there are too many witnesses.
I'm not lazy, I'm in energy-saving mode.
Teamwork: blaming someone else, but nicely.
Every file is a 'final' file until 'final_v2' shows up.
My favourite machine at the gym is the vending machine.
Don't worry if plan A fails. The alphabet has 25 more letters.
If tea can't fix it, you're not drinking enough tea.
Today's forecast: 99% chance of awesomeness.
I followed my heart and it led me to the fridge.
Deadlines are like puppies: they come running faster than you expect.
Life is better when you're laughing. And when the totals match.
The sum of your parts is greater — unless the cell is formatted as text.
Some days the best thing about my job is that the chair spins.
Pretend you're a cloud: you're light, you float, and nothing sticks to you.
Be the reason someone smiles today. Or at least the reason the report is green.
Monday called. I told it I'm busy.
Errors are just the file's way of asking for attention.
Hydrate or diedrate. The puppy insists.
Behind every successful person is a lot of unsuccessful years and a very tired laptop.
I'm not arguing, I'm just explaining why I'm right. With data.
A balanced diet is a samosa in each hand.
Sorry for what I said when the file was loading.
You miss 100% of the shots you don't take. And 50% of the cells you don't check.
My spirit animal is a sloth on a deadline.
Keep your friends close and your backups closer.
Why fall in love when you can fall asleep?
If life gives you lemons, add them to the summary tile.
Me: I'll just check one thing. Also me, 3 hours later: wow, look at all these things.
Inner peace is when your Excel opens without 'repair' messages.
Not all heroes wear capes. Some just name their files properly.
The road to success is always under construction. Mind the cones.
Everything is figure-outable.
I need a six-month vacation, twice a year.
Fun fact: the result file never judges you.
One day you'll look back on this and laugh. Probably tomorrow.
Life tip: always keep a snack in reserve. For emergencies. Like boredom.
Tea first. Then world domination. Then this report.
The 'Run' button believes in you. So do we.
Even the moon goes through phases. Your mood is allowed to as well.
If you can't convince them, confuse them with a pivot table.
Be the 'PASS' you wish to see in the world.
Working hard or hardly working? Today: the first one, mostly.
Smile — it confuses people.
Born to shine, forced to work. Shining anyway.
Some call it multitasking. I call it doing two things badly at once. Do one thing well.
Eat, sleep, check, repeat.
Your vibe attracts your tribe — and your tribe brings biryani.
I'm on a 30-day diet. So far I've lost 15 days.
Always remember you're unique. Just like everyone else's spreadsheet.
Silence is golden. Unless you have a puppy, then it's suspicious.
The best things in life are free. Like the second cup of chai.
I'm not short on time, I'm just in high-efficiency mode.
Be strong. Your coffee is counting on you.
Fridays are proof that patience pays off.
Don't stress. Do your best. Forget the rest.
Today you will be amazing. The data has spoken."""

QUOTES = [(q.strip(), "motivation") for q in _MOTIVATION.splitlines() if q.strip()] + \
         [(q.strip(), "smile") for q in _SMILE.splitlines() if q.strip()]


class ShuffleBag:
    """Never-ending, never-repeating-in-a-row: shows every item once in random order, then reshuffles."""

    def __init__(self, items):
        self.items = list(items)
        self.bag = []
        self.history = []
        self.pos = -1

    def next(self):
        if self.pos + 1 < len(self.history):
            self.pos += 1
            return self.history[self.pos]
        if not self.bag:
            last = self.history[-1] if self.history else None
            self.bag = self.items[:]
            random.shuffle(self.bag)
            if len(self.bag) > 1 and self.bag[-1] == last:
                self.bag[0], self.bag[-1] = self.bag[-1], self.bag[0]
        item = self.bag.pop()
        self.history.append(item)
        if len(self.history) > 300:
            self.history = self.history[-200:]
        self.pos = len(self.history) - 1
        return item

    def prev(self):
        if self.pos > 0:
            self.pos -= 1
            return self.history[self.pos]
        return self.history[self.pos] if self.history else self.next()


def inspirations():
    """Ayat and Ahadith mixed: (kind, arabic, english, reference)."""
    return [("AYAH",) + a for a in AYAT] + [("HADITH",) + h for h in AHADITH]


# ---------------------------------------------------------------------------------------------- greetings
# phase -> (headlines, sub-lines)
GREETINGS = {
    "fajr": (["Assalamu alaikum, early riser", "A blessed early start", "Peaceful morning", "Up before the sun"],
             ["The world is quiet — the perfect time to think clearly.", "Barakah lives in the early hours.",
              "Fresh air, fresh mind, fresh start."]),
    "morning": (["Good morning", "Rise and shine", "Morning, sunshine", "Hello, bright mind", "A fresh new day"],
                ["A fresh page — let's make it count.", "Tea in hand, focus on. Let's go.",
                 "Today has good things written all over it.", "Bismillah — let's begin.",
                 "New day, clean data, clear mind."]),
    "noon": (["Good afternoon", "Hello there", "Afternoon, champ", "Halfway there"],
             ["The day is at its brightest — so are you.", "Don't forget to pause for Dhuhr and lunch.",
              "Keep the momentum going.", "Steady hands, sharp checks."]),
    "afternoon": (["Good afternoon", "Afternoon glow", "Still going strong", "Hey, superstar"],
                  ["The finish line of the day is in sight.", "A quick stretch and a sip of water would be perfect.",
                   "Asr light, calm mind.", "Small wins add up — keep collecting them."]),
    "evening": (["Good evening", "Golden hour", "Evening, star", "Hello, golden soul"],
                ["The sky is painting just for you.", "Wrap up strong, then rest well.",
                 "Maghrib breeze and a job well done.", "Time to make today's work shine."]),
    "night": (["Good evening", "Late-night focus", "Hello, night owl", "Calm night"],
              ["The stars are keeping you company.", "Finish gently — tomorrow is another chance.",
               "Quiet hours, clear thoughts.", "Don't forget to rest those eyes."]),
    "late": (["Still awake?", "Hello, moonlight", "Burning the midnight oil", "Night owl mode"],
             ["Sleep is productive too, you know.", "The moon says: wrap up and get some rest.",
              "Even the stars take breaks. You should too."]),
}


def phase_for(hour: float) -> str:
    if 4 <= hour < 6:
        return "fajr"
    if 6 <= hour < 12:
        return "morning"
    if 12 <= hour < 14:
        return "noon"
    if 14 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 19.5:
        return "evening"
    if 19.5 <= hour < 24:
        return "night"
    return "late"


# ---------------------------------------------------------------------------------------------- puppy reminders
REMINDERS = {
    "hello": ["Assalamu alaikum! I'm CupCake 🐾 I'll remind you about water, meals and little breaks.",
              "Woof! CupCake reporting for duty. I'll keep an eye on your water and meals today 🐶"],
    "water": ["Woof! Time for a glass of water 💧", "Hydration check! A few sips, please 💧",
              "Your brain is 75% water. Top it up! 💧", "Water break! I'll guard the spreadsheet 🐾"],
    "stretch": ["Stand up, stretch those arms high! 🙆 Your back says thank you.",
                "Time for a mini walk — even to the window and back 🚶",
                "Roll your shoulders, take three deep breaths. Ahh, better 🌿"],
    "eyes": ["Eye break! Look at something far away for 20 seconds 👀",
             "Blink, blink! Rest your eyes for a moment 👀",
             "Look out the window for 20 seconds — screens can wait 🌤"],
    "breakfast": ["Breakfast time! A good day starts with a good breakfast 🍳",
                  "Have you had breakfast? Paratha, eggs, anything — just eat! 🥞"],
    "lunch": ["Lunch time! 🍛 Step away from the screen and enjoy your food.",
              "Woof! It's lunchtime — the spreadsheet will wait, I promise 🍱"],
    "tea": ["Chai time! ☕ A little break and a little snack.", "Evening tea break ☕ — you've earned it!"],
    "dinner": ["Dinner time! 🍽 Eat well and rest well.", "It's dinner o'clock 🍲 — time to refuel."],
    "sleep": ["It's getting late 🌙 Rest is part of the work too.", "Bedtime soon? Your eyes deserve some sleep 😴"],
}
