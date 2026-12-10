"""Build the Kazakh project report from saved evidence; never fit/change models."""
from pathlib import Path
import hashlib
import html
import json
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ASSETS = OUT / 'assets'
ASSETS.mkdir(exist_ok=True)

def read(name):
    return json.loads((ROOT / 'reports' / f'{name}.json').read_text(encoding='utf-8'))

metrics, diagnostics, eda = read('metrics'), read('diagnostics'), read('eda')
baseline = json.loads((ROOT/'baseline_v1/reports/metrics.json').read_text(encoding='utf-8'))
split, experiments, demo = read('split'), read('experiments'), read('demo')
order = ['popularity','content','linear','ridge','mlp','xgboost']
labels = {'popularity':'Popularity', 'content':'Content-Based', 'linear':'Linear Regression',
          'ridge':'Ridge', 'mlp':'MLP', 'xgboost':'XGBoost'}
f = lambda x: f'{x:.4f}'

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'figure.dpi':150,'savefig.dpi':180})

def save(fig, name):
    fig.tight_layout()
    path=ASSETS/name
    fig.savefig(path,bbox_inches='tight',facecolor='white')
    plt.close(fig)
    return path

fig,ax=plt.subplots(figsize=(8,3.1))
ratings=list(eda['rating_distribution'])
ax.bar(ratings,list(eda['rating_distribution'].values()),color='#b83e45')
ax.set(xlabel='Баға',ylabel='Бағалар саны')
rating_plot=save(fig,'rating_distribution_kk.png')

fig,ax=plt.subplots(figsize=(8,3.2))
y=list(range(6))
ax.barh([n-.17 for n in y],[metrics['models'][k]['validation']['RMSE'] for k in order],height=.32,label='Validation',color='#697e93')
ax.barh([n+.17 for n in y],[metrics['models'][k]['test']['RMSE'] for k in order],height=.32,label='Бұрын қаралған Test',color='#b83e45')
ax.set_yticks(y,[labels[k] for k in order]);ax.invert_yaxis()
ax.set_xlabel('RMSE (төмен болғаны жақсы)');ax.legend(loc='lower right',fontsize=8)
rmse_plot=save(fig,'model_rmse_kk.png')

fig,ax=plt.subplots(figsize=(8,3.0))
for key in ['popularity','linear','ridge','mlp','xgboost']:
    ax.plot([5,10,20],[metrics['models'][key][f'cold_{n}']['RMSE'] for n in [5,10,20]],marker='o',label=labels[key],linewidth=1.4)
ax.set(xlabel='Алғашқы бағалар саны',ylabel='RMSE',xticks=[5,10,20])
ax.legend(ncol=3,fontsize=8);cold_plot=save(fig,'cold_start_kk.png')

fig,ax=plt.subplots(figsize=(8,3.2))
ax.set(xlim=(0,10),ylim=(0,5));ax.axis('off')
def box(x,y,w,h,title,color='#e8edf2'):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.07',facecolor=color,edgecolor='#435266',linewidth=1))
    ax.text(x+w/2,y+h/2,title,ha='center',va='center',fontsize=9)
def arrow(a,b,label=''):
    ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','color':'#435266','lw':1.4})
    if label:ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+.18,label,ha='center',fontsize=8)
box(.15,3.5,2,1.05,'Браузер\nReact + TypeScript')
box(3.2,3.5,2.3,1.05,'FastAPI\nАвторизация және API')
box(7,3.5,2.7,1.05,'MLRuntime\n6 сақталған модель')
box(3.2,.6,2.3,1.05,'SQLite\nПрофиль, бағалар, кэш')
box(7,.6,2.7,1.05,'TMDB API v3\nМетадеректер ғана')
arrow((2.2,4),(3.12,4),'HTTP / JSON')
arrow((5.58,4),(6.93,4),'Белгілер → болжам')
arrow((4.35,3.4),(4.35,1.75),'SQLAlchemy')
arrow((7,1.1),(5.58,1.1),'Фондық кезек / TLS')
ax.text(.3,1.1,'MovieLens → уақыттық оқыту\n→ joblib артефактілері\n(офлайн кезең)',fontsize=9,va='center')
architecture_plot=save(fig,'architecture_kk.png')

pages=[]
def page(title,blocks,kind='body'):
    pages.append({'title':title,'blocks':blocks,'kind':kind})
def p(text):return {'type':'p','text':text}
def h(text):return {'type':'h','text':text}
def table(headers,rows,caption):return {'type':'table','headers':headers,'rows':rows,'caption':caption}
def image(path,caption,height=None):return {'type':'image','path':str(path),'caption':caption,'height_cm':height}
def formula(text):return {'type':'formula','text':text}

page('CineMatch',[
 p('ЖОБАЛЫҚ ЖҰМЫС БОЙЫНША ЕСЕП'),
 p('Машиналық оқыту негізіндегі фильмдерді жекелендіріп ұсыну веб-жүйесі'),
 p('Орындаған: __________________________________'),
 p('Тобы: ________________________________________'),
 p('Жетекші: _____________________________________'),
 p('2026 жыл'),
],kind='cover')

page('Аңдатпа және мазмұны',[
 p('CineMatch — пайдаланушы бағаларына сүйеніп фильмдер ұсынатын оқу жобасы. Жұмыста MovieLens деректері негізінде алты әдіс салыстырылып, сақталған модельдер FastAPI сервері мен React интерфейсіне біріктірілді. SQLite пайдаланушы деректерін және TMDB метадеректерін сақтайды. Интерфейс қазақша; фильмдердің орысша және түпнұсқа атаулары сақталады. Есепте модель сапасы, дерек ағып кетуінен қорғаныс, cold start, жекелендіру, тестілеу және жүйенің шектеулері қарастырылады.'),
 p('Кілт сөздер: ұсыным жүйесі, MovieLens, регрессия, MLP, XGBoost, FastAPI, React, TMDB, қазақша интерфейс.'),
 h('Мазмұны'),
 p('Кіріспе — 3\n1. Деректер және зерттеу — 4\n2. Жүйе архитектурасы — 5\n3. Белгілерді дайындау — 6\n4. Уақыттық бөлу және Data Leakage — 7\n5. Ұсыным әдістері — 8\n6. MLP және Ridge тәжірибелері — 9\n7. Бағалау хаттамасы — 10\n8. Модельдерді салыстыру — 11\n9. Жекелендіруді тексеру — 12\n10. Cold start және тізім қасиеттері — 13\n11. Backend және дерекқор — 14\n12. Frontend — 15\n13. TMDB және қазақша локализация — 16\n14. Тестілеу және қауіпсіздік — 17\nҚорытынды — 18\nПайдаланылған дереккөздер — 19\nҚосымша: іске қосу және нәтижелерді тексеру — 20'),
])

page('Кіріспе',[
 p('Фильм каталогы үлкейген сайын пайдаланушыға өз талғамына сәйкес туындыны табу қиындайды. Орташа рейтинг жалпы пікірді көрсеткенімен, нақты адамның таңдауын толық сипаттамайды. Ұсыным жүйесі тарихи бағалар мен фильм сипаттамаларын біріктіріп, келесі таңдауды жеңілдетуге бағытталады.'),
 p('Жұмыстың мақсаты — CPU жағдайында жұмыс істейтін, машиналық оқыту нәтижесін нақты веб-қосымшаға біріктіретін түсінікті фильм ұсыну жүйесін әзірлеу. Жоба үшін 16 ГБ жедел жады бар компьютерге сай қарапайым архитектура таңдалды; GPU міндетті емес.'),
 h('Міндеттер'),
 p('MovieLens деректерін зерттеу; уақыттық бөлуді ұйымдастыру; фильм мен пайдаланушы белгілерін құру; Popularity, Content-Based, Linear Regression, Ridge, MLP және XGBoost әдістерін салыстыру; ұсынымдарды API арқылы беру; бағалау мен жеке тізімдерді іске асыру; TMDB метадеректерін кэштеу; интерфейсті қазақшалау; функционалдық және ML тесттерін орындау.'),
 h('Зерттеу нысаны және нәтижесі'),
 p('Зерттеу нысаны — фильмдерге қойылған тарихи бағалар және жаңа пайдаланушының жеке бағалау тарихы. Шешілетін есеп — бағаланбаған фильм үшін 0.5–5 шкаласында болжам жасап, кандидаттарды соған сәйкес реттеу. Жүйе фильмнің міндетті түрде ұнайтынын немесе сәйкестік пайызын есептейді деп мәлімдемейді.'),
 p('Нәтиже — оқыту, эксперименттер және пайдаланушыға арналған веб-қосымша біріктірілген CineMatch жобасы. Бұл есеп сақталған артефактілер мен тексерулерді сипаттайды; есеп дайындау үшін модельдер қайта оқытылған жоқ.'),
])

page('1. Деректер және бастапқы зерттеу',[
 p('Негізгі дереккөзі — GroupLens жариялаған MovieLens Latest Small жинағы [1]. Нақты өлшемдер жобаға жүктелген CSV файлдарынан есептелген. Latest жинағы уақыт өте өзгеруі мүмкін болғандықтан, жобада дереккөз бен архивтің SHA-256 мәні dataset_source.json файлында сақталған.'),
 table(['Файл','Жол саны','Негізгі өрістер'],[
 ['movies.csv',str(eda['movies']['shape'][0]),'movieId, title, genres'],
 ['ratings.csv',str(eda['ratings']['shape'][0]),'userId, movieId, rating, timestamp'],
 ['tags.csv',str(eda['tags']['shape'][0]),'userId, movieId, tag, timestamp'],
 ['links.csv',str(eda['links']['shape'][0]),'movieId, imdbId, tmdbId'],
 ],'1-кесте — MovieLens файлдарының құрылымы'),
 p('Жинақта 610 пайдаланушы, 9 742 фильм және 100 836 баға бар. Бағалар 0.5 қадамымен 0.5–5 аралығында беріледі. movies, ratings және tags негізгі бағандарында бос мәндер табылмаған; links.csv файлында 8 TMDB ID жоқ. Қайталанған пайдаланушы–фильм баға жұптары анықталмаған.'),
 image(rating_plot,'1-сурет — Жобадағы бағалардың нақты үлестірімі (eda.json).'),
 p('Бағалар біркелкі таралмаған: 4.0 бағасы жиірек кездеседі. Фильмдер мен пайдаланушылар бойынша белсенділік те тең емес. Сондықтан сирек бағаланған фильмнің жоғары орташа бағасы тұрақты танымалдықтың дәлелі ретінде қарастырылмайды.'),
])

page('2. Жүйе архитектурасы',[
 p('CineMatch офлайн ML кезеңінен және онлайн веб-қосымшадан тұрады. Офлайн кезең CSV деректерін өңдеп, модельдер мен есептерді сақтайды. Онлайн кезең пайдаланушы тарихын оқып, осы сақталған модельдер арқылы болжам береді. Сервердің кәдімгі сұрауы модельді қайта оқытпайды.'),
 image(architecture_plot,'2-сурет — Негізгі компоненттердің өзара байланысы.'),
 table(['Қабат','Технология','Міндеті'],[
 ['ML','Python, pandas, NumPy, scikit-learn, XGBoost','Белгілер, оқыту және бағалау'],
 ['Backend','FastAPI, Pydantic, SQLAlchemy','API, авторизация, ұсынымдар'],
 ['Дерекқор','SQLite, Alembic','Аккаунттар, бағалар, тізімдер, кэш'],
 ['Frontend','React, TypeScript, Vite, TanStack Query','Қазақша веб-интерфейс'],
 ['Метадеректер','TMDB API v3, HTTPX','Постер, фон және сипаттама'],
 ],'2-кесте — Технологиялық стек'),
 p('MLRuntime модельдерді сервер іске қосылғанда бір рет жүктейді. FeatureBuilder оқыту, бағалау және ұсыным беру кезінде ортақ белгілер схемасын қолданады. TMDB жүктеуі бөлек фондық кезекте орындалады; ол модель кірістерін және MovieLens рейтингтерін алмастырмайды.'),
])

page('3. Белгілерді дайындау',[
 p(f'Бастапқы белгілер саны — {metrics["feature_count"]}. Пайдаланушы мен фильм ID мәндері іздеу кілті ретінде қолданылады; олардың сандық шамасы модельге мағыналы белгі ретінде берілмейді. Бұл жаңа тіркелген пайдаланушыға да өз бағалау тарихы арқылы ұсыным алуға мүмкіндік береді.'),
 table(['Топ','Құрамы'],[
 ['Фильм','Жанрлардың multi-hot векторы; шыққан жылы; жыл жоқтығының индикаторы; тарихи орташа және log(1 + бағалар саны)'],
 ['Мәтіндік мазмұн','Уақыты қолжетімді тегтердің TF-IDF векторы; сөздік көлемі 32 сөзбен шектелген'],
 ['Пайдаланушы','Орташа баға; log(1 + тарих ұзындығы); жанрлар бойынша тегістелген бағалар; тегтер профилі'],
 ['Өзара әрекеттесу','Жанр мен талғам көбейтінділері; жанрлық сәйкестік; тегтердің cosine ұқсастығы және компоненттік көбейтінділері'],
 ],'3-кесте — Белгілер топтары'),
 p('Жанрлық орташа мән пайдаланушының орташа бағасы деңгейіндегі бес жалған бақылаумен тегістеледі. Жанрлық талғам осы орташа мәннен ауытқу ретінде беріледі. Тегтер профилінде фильмнің салмағы rating − 3 болады: жоғары баға оң, төмен баға теріс үлес қосады.'),
 h('Тұрақты масштабтау'),
 p('StableScaler train жиынында StandardScaler статистикаларын есептейді. Дисперсиясы 10⁻⁶ немесе одан төмен бағандар алынып тасталады. Масштабтың төменгі шегі 0.1: бұл сирек тегтің өте кіші стандартты ауытқуына бөлгенде шамадан тыс күшеюін азайтады. Нақты белгілердің мәндері жасанды түрде қиылмайды.'),
 formula('zⱼ = (xⱼ − μⱼ) / max(σⱼ, 0.1)'),
 p('Диагностикада бір нөлдік дисперсиялы баған анықталған; масштабтаудан кейін модельге 131 белсенді белгі беріледі. PCA бөлек зерттеу құралы ретінде пайдаланылады, негізгі ұсыным моделінің орнына қолданылмайды. Алғашқы екі компонент дисперсияның шамамен 8.56%-ын түсіндіреді; екіөлшемді сурет бүкіл белгілер кеңістігін толық көрсетпейді.'),
])

page('4. Уақыттық бөлу және Data Leakage',[
 p('Кездейсоқ бөлу уақыт бойынша болашақ ақпаратты өткеннің белгісіне айналдыруы мүмкін. Сондықтан негізгі бөлу бүкіл дерек бойынша timestamp шекараларымен орындалған. Cold start үшін бөлінген пайдаланушылар оқыту мен фондық статистикаға енгізілмеген.'),
 table(['Бөлік','Бағалар саны','Рөлі'],[
 ['Train',str(split['rows']['train']),'Модель салмақтары мен түрлендірулерді үйрету'],
 ['Validation',str(split['rows']['validation']),'Конфигурацияны салыстыру'],
 ['Бұрын қаралған Test',str(split['rows']['test']),'Сипаттамалық қорытынды салыстыру'],
 ['Cold пайдаланушылар',str(split['rows']['cold']),'Жаңа пайдаланушы сценарийлеріне резерв'],
 ],'4-кесте — Сақталған дерек бөлінісі (split.json)'),
 p('Бір timestamp тобының барлық бағасы алдымен бұрынғы күй бойынша есептеліп, содан кейін бірге тарихқа қосылады. Демек, сол сәттегі бір баға екінші бағаның белгісіне айналмайды. Тегтер де тек сұрау уақытынан қатаң ертерек болса қолжетімді.'),
 p('Validation белгілерінде тек train фоны пайдаланылады. Test кезеңінде фон train + validation тарихымен толтырылады, бірақ модель салмақтары мен масштабтау параметрлері test бойынша қайта үйретілмейді. Сөздік пен түрлендірулер train шегінде құрылады.'),
 h('Гиперпараметр таңдау'),
 p('Бұрынғы test нәтижелері қаралғандықтан, оны жаңа параметр таңдау үшін қолдануға болмайды. Жобада негізгі validation RMSE мен train ішіндегі ертерек уақыттық holdout RMSE тең салмақпен орташа алынады. Ішкі тәжірибеде 55 561 ертерек және 13 891 кейінгі жол бар; түрлендірулер қайтадан тек ертерек бөлікке үйретіледі.'),
 p('Таза, бұрын қолданылмаған бақылау жиыны жоқ. Сондықтан қайталанған test көрсеткіштері тәуелсіз жалпылау дәлелі ретінде емес, бұрынғы нұсқамен сипаттамалық салыстыру ретінде беріледі.'),
])

page('5. Ұсыным әдістері',[
 h('5.1. Popularity және Content-Based'),
 p('Popularity Baseline фильмнің тарихи бағасын 20 жалған бағамен жалпы тарихи орташаға қарай тегістейді. Бұл бір ғана жоғары бағасы бар фильмнің тізім басына кездейсоқ шығуын азайтады. Бір фильмнің базалық болжамы пайдаланушылар үшін бірдей; көрілген фильмдерді алып тастау соңғы тізімді өзгерте алады.'),
 formula('r̂ = (sum_movie + 20 × historical_mean) / (count_movie + 20)'),
 p('Content-Based Filtering жанрлар мен тегтер профилінің cosine ұқсастығын қолданады. Жобада оны рейтингке айналдыру үшін тұрақты эвристика берілген: user_mean + 0.8 × genre_cosine + 0.2 × tag_cosine. Бұл үйретілген, калибрленген рейтинг моделі де, сәйкестік ықтималдығы да емес.'),
 h('5.2. Linear Regression және Ridge'),
 p('Сызықтық регрессия белгілердің салмақталған қосындысымен бағаны болжайды. Жанр–пайдаланушы және тег–пайдаланушы өзара әрекеттесулері белгілерде алдын ала берілген. Ridge квадраттық коэффициент айыбын қосады және корреляцияланған белгілер жағдайында салмақтардың шамадан тыс өсуін тежеуге бағытталған [2].'),
 formula('Ridge: min₍w₎ Σᵢ(yᵢ − xᵢᵀw)² + α‖w‖²'),
 h('5.3. MLP және XGBoost'),
 p('MLP — ReLU жасырын қабаттары бар көпқабатты регрессор. Қарастырылған архитектуралар: (32, 16), (64, 32), (64, 32, 16). Таңдалған нұсқа — 131 → 64 → 32 → 16 → 1, alpha = 10.0 [3]. Early stopping-тің ішкі кездейсоқ бөлінісі сыртқы уақыттық validation-ды алмастырмайды.'),
 p('XGBoost шешім ағаштарының градиенттік бустингін қолданады [4]. Таңдалған параметрлер: 450 ағаш, тереңдігі 4, learning_rate = 0.05, subsample = 0.8 және reg_lambda = 5.0. Қосымша backend және интерфейс кезеңдерінде бұл модельдер қайта оқытылмаған.'),
])

mlp_trials=[row for row in experiments if row['model']=='mlp']
page('6. MLP және Ridge тәжірибелері',[
 p('Бастапқы демонстрацияда талғамы қарама-қарсы екі профильге MLP ұсынған он фильмнің тоғызы ортақ болған. Әр профильдегі тоғыз болжам clipping-тен кейін 5.0-ге айналған. Шикі максимумдар шамамен 9.2751 және 21.5337 болған: орташа RMSE сирек, бірақ Top-10-ды толтырған осындай ауытқуларды жеткілікті ашпаған.'),
 p('Негізгі себептердің бірі — сирек тегтік өзара әрекеттесулердің өте шағын масштабқа бөлінуі және тарихи/онлайн тег профилін есептеу жолдарының айырмашылығы. Ортақ FeatureBuilder және StableScaler осы сәйкессіздікті азайтты. Модель болжамдары демонстрацияны әдемі көрсету үшін қолмен өзгертілген жоқ.'),
 table(['Жасырын қабаттар','α','Validation RMSE','Ерте RMSE','Орташа'],[
 ['–'.join(map(str,row['params'].get('architecture',[]))),str(row['params'].get('alpha')),
 f(row['validation']['RMSE']),f(row['earlier_temporal_validation']['RMSE']),f(row['selection_mean_RMSE'])]
 for row in mlp_trials
 ],'5-кесте — MLP конфигурацияларын test-ті қолданбай салыстыру'),
 p('Таңдалған MLP train RMSE = 0.8740, validation RMSE = 0.9887. Айырмашылықта шамадан тыс үйрену де, уақыттық таралу өзгерісі де болуы мүмкін; оны тек бір себепке жатқызуға болмайды. Жаңа профильдердегі шикі болжамдар әрқашан шкала ішінде болады деген кепілдік жоқ.'),
 p('Ridge үшін α = 1, 100 және 1000 салыстырылып, 1000 таңдалды. Масштабтау OLS-ті өздігінен регуляризацияламайды. Коэффициенттерді себеп-салдарлық маңыздылық ретінде түсіндіру де дұрыс емес.'),
])

page('7. Бағалау хаттамасы және метрикалар',[
 p('Бағалау екі міндетті ажыратады: нақты жұлдыздық бағаны болжау және бағасы белгілі кандидаттарды реттеу. Болжамның қолданушыға берілетін шкаласы барлық әдістерде бірдей: [0.5; 5]. Шикі мәндер бөлек сақталып, шкаладан тыс үлесі диагностикада көрсетіледі.'),
 formula('MAE = (1/n) Σ|yᵢ − r̂ᵢ|'),
 formula('MSE = (1/n) Σ(yᵢ − r̂ᵢ)²;   RMSE = √MSE'),
 formula('R² = 1 − Σ(yᵢ − r̂ᵢ)² / Σ(yᵢ − ȳ)²'),
 p('MAE мен RMSE төмен болғаны жақсы. R² орташа мәнмен болжауға қатысты түсіндірілген өзгерісті сипаттайды және теріс болуы мүмкін. Ол ұсынымның жеке пайдаланушыға ұнау пайызы емес.'),
 h('Observed-candidate reranking'),
 p('Әр пайдаланушы үшін кейінге қалдырылған, бағасы белгілі фильмдер ғана ранжирленеді. Релеванттылық шарты — нақты rating ≥ 4. Есепке кемінде 10 кандидаты және кемінде бір релевантты фильмі бар пайдаланушылар кіреді. Бірдей болжамдар movieId арқылы тұрақты реттеледі.'),
 formula('Precision@10 = Top-10 ішіндегі релевантты фильмдер / 10'),
 formula('Recall@10 = Top-10 ішіндегі релевантты фильмдер / барлық релевантты кандидаттар'),
 formula('NDCG@10 = DCG@10 / IDCG@10'),
 p('DCG бинарлық релеванттылықты орын бойынша log₂ жеңілдігімен қосады. Көрсеткіштер пайдаланушылар бойынша макроорташа алынады. Бұл толық каталогтан іздеудің тәуелсіз бағасы емес: тек бұрын бағаланған фильмдер қаралатындықтан, exposure bias сақталады. Бағаның болмауы теріс баға деп қабылданбайды.'),
])

page('8. Модельдерді салыстыру нәтижелері',[
 table(['Әдіс','Val. RMSE','Test MAE','Test RMSE','Test NDCG@10'],[
 [labels[k],f(metrics['models'][k]['validation']['RMSE']),f(metrics['models'][k]['test']['MAE']),
  f(metrics['models'][k]['test']['RMSE']),f(metrics['models'][k]['test']['NDCG@10'])] for k in order
 ],'6-кесте — Сақталған метрикалар. Test бұрын қаралған, тәуелсіз бақылау емес.'),
 image(rmse_plot,'3-сурет — Validation және бұрын қаралған Test RMSE салыстыруы.'),
 p('XGBoost ең төмен test RMSE көрсетеді: 1.0433; MAE = 0.8212, MSE = 1.0884, R² = 0.1203. Алайда ең жоғары test NDCG@10 MLP моделінде — 0.7334. Сондықтан рейтинг қатесінің азаюы реттеу сапасының барлық көрсеткішінде жеңісті білдірмейді.'),
 p('Content-Based нәтижесі Popularity-ден төмен: RMSE 1.1316 және NDCG@10 0.6507. Ridge пен OLS RMSE мәндері өте жақын: 1.066663 және 1.066680. Мұндай шағын айырманы практикалық тұрғыдан елеулі жақсару деп көрсетуге негіз жоқ.'),
 p('Бастапқы MLP test RMSE 1.0806-дан 1.0715-ке азайғанымен, XGBoost validation RMSE 0.9816-дан 0.9833-ке нашарлаған. XGBoost test NDCG де 0.7237-ден 0.7222-ге төмендеген. Теріс нәтижелер қорытындыдан шығарылған жоқ.'),
])

page('9. Жекелендіруді тәжірибелік тексеру',[
 p('Жекелендірудің пайдасын тек тізімдердің әртүрлі болуымен дәлелдеуге болмайды. Сондықтан movie-only нұсқасы мен movie + user нұсқасы бірдей жолдар, seed және таңдалған параметрлер арқылы салыстырылды. Movie-only-дан пайдаланушы белгілері мен барлық пайдаланушы–фильм өзара әрекеттесулері алынды; фильмнің тарихи статистикасы сақталды.'),
 table(['Модель','Val: фильм','Val: + user','Test: фильм','Test: + user'],[
 [labels[k],f(diagnostics['ablation'][k]['movie_only']['validation']['RMSE']),
  f(diagnostics['ablation'][k]['movie_and_user']['validation']['RMSE']),
  f(diagnostics['ablation'][k]['movie_only']['test']['RMSE']),
  f(diagnostics['ablation'][k]['movie_and_user']['test']['RMSE'])] for k in ['ridge','mlp','xgboost']
 ],'7-кесте — Жекелендірудің ablation нәтижелері'),
 p('Validation-де пайдаланушы белгілері үш модельге де көмектескен. Бұрын қаралған Test-де Ridge және MLP үшін movie-only RMSE сәл жақсы, ал XGBoost-та жеке белгілермен қате айқынырақ төмен. Демек, әсер модельге және уақыт кезеңіне тәуелді. Movie-only бөлек бапталмағандықтан, бұл барлық мүмкін контенттік модельдермен әділ оңтайландырылған жарыс емес.'),
 table(['Әдіс','Екі профильдегі ортақ Top-10 фильмдер'],[
 [labels[k],str(demo['comparison'][k]['shared_top10'])] for k in order
 ],'8-кесте — Сақталған қарама-қарсы талғамдар демонстрациясы'),
 p('Жаңартылған MLP екі профильге бір ғана ортақ фильм ұсынды; Popularity үшін он фильм де ортақ. Бұл профильдің ұсынымға әсер ететінін көрсетеді. Бірақ әртүрлілік өздігінен ұсынылған фильмдердің пайдаланушыға ұнайтынын немесе сапаның жақсарғанын дәлелдемейді.'),
])

page('10. Cold start және ұсыным тізімдері',[
 p('Пайдаланушы бес фильмнен аз бағаласа, жүйе танымалдық пен өзі таңдаған жанрларды қолданады. Бес бағадан кейін таңдалған модель іске қосылады. 5/10/20 тарихын салыстыруда 10 пайдаланушы және бірдей 1 667 болашақ баға қолданылған; олардың бағалары оқытуға енгізілмеген.'),
 table(['Әдіс','5 баға','10 баға','20 баға'],[
 [labels[k],*[f(metrics['models'][k][f'cold_{n}']['RMSE']) for n in [5,10,20]]] for k in order
 ],'9-кесте — Бірдей cold пайдаланушылардағы RMSE'),
 p('Бұл шағын топта он бағадан жиырмаға өту жеке әдістердің қатесін ұлғайтқан. Көбірек тарих сапаның міндетті түрде артуына кепілдік бермейді. MovieLens-те қолданушының өзі таңдаған сүйікті жанрлары жоқ: осы интерфейс функциясының дәлдігін болашақ бағалардан жанрларды шығарып жасанды өлшеу жүргізілмеген.'),
 table(['Әдіс','Coverage, %','Diversity','Jaccard қашықтығы'],[
 [labels[k],f"{100*diagnostics['catalog_list_properties'][k]['catalog_coverage']:.2f}",
  f(diagnostics['catalog_list_properties'][k]['mean_intra_list_diversity']),
  f(diagnostics['catalog_list_properties'][k]['mean_pairwise_personalization_jaccard_distance'])] for k in order
 ],'10-кесте — 10 профиль, 3 176 жарамды фильм бойынша тізім қасиеттері'),
 p('Coverage — Top-10 тізімдеріне түскен бірегей фильмдердің жарамды каталогтағы үлесі. Diversity — тізім ішіндегі жанр+тег cosine қашықтығы. Jaccard қашықтығы профильдер арасындағы тізім айырмашылығын көрсетеді. Бұл өлшемдер бағаланбаған фильмдердің релеванттылығын анықтамайды.'),
])

page('11. Backend және дерекқор',[
 p('Backend FastAPI арқылы HTTP/JSON интерфейсін ұсынады [5]. Pydantic сұрау мен жауап құрылымын тексереді. SQLAlchemy параметрленген сұраулармен SQLite-ға қатынайды; Alembic схема өзгерістерін миграциялар ретінде сақтайды. Қолданушы деректері MovieLens-тің оқыту пайдаланушыларынан бөлек.'),
 table(['Кесте','Негізгі деректер және байланыстар'],[
 ['users','Аккаунт, username/email, Argon2id password hash'],
 ['movies','MovieLens movie_id, тарихи рейтинг, tmdb_id, TMDB кэші'],
 ['ratings','user_id → users; movie_id → movies; 0.5–5 бағасы'],
 ['favorites','Пайдаланушы–фильм құрама кілті'],
 ['watchlist','Пайдаланушы–фильм құрама кілті'],
 ['user_preferences','Пайдаланушыға бір жазба: жанрлар және selected_model'],
 ],'11-кесте — SQLite логикалық моделі'),
 p('Бағалар үшін пайдаланушы–фильм жұбы бірегей. Foreign key және CHECK шектеулері баға ауқымы мен жарты балдық қадамды қорғайды. Аккаунттар мен жеке тізімдер ағымдағы Bearer JWT пайдаланушысына тиесілі болуы тиіс.'),
 table(['API бағыты','Қызметі'],[
 ['/api/auth/*','Тіркелу, кіру және ағымдағы аккаунт'],
 ['/api/movies/*','Каталог, іздеу, метадеректер, ұқсас фильмдер'],
 ['/api/ratings; /api/favorites; /api/watchlist','Бағалар мен жеке тізімдер'],
 ['/api/recommendations; /compare; /predict/{id}','Ұсыным, модельдерді салыстыру, жеке болжам'],
 ['/api/ml/*; /api/demo/*','ML Lab және тәуелсіз профиль демонстрациясы'],
 ['/api/health; /api/tmdb/status','Жұмысқа дайындық және метадерек кэші күйі'],
 ],'12-кесте — API функционалдық топтары'),
 p('Бағаны өзгерту профильді қайта есептеуге және ұсынымдарды жаңартуға әкеледі, бірақ модель салмақтарын қайта үйретпейді. Ұсынымнан бұрын бағаланған фильмдер алынып тасталады. Қазіргі іске қосу жергілікті ортаға арналған; көпсерверлі өндірістік орналастыру бұл жұмыста тексерілмеген.'),
])

page('12. Frontend және пайдаланушы сценарийі',[
 p('Frontend React пен TypeScript негізінде Vite арқылы жиналады [6]. React Router беттер арасындағы ауысуды, TanStack Query серверлік деректерді кэштеу мен жаңартуды басқарады. Интерфейс негізгі бет, каталог, фильм беті, жеке ұсынымдар, профиль, жинақ, onboarding, ML Lab, ML Demo және жоба туралы беттерден тұрады.'),
 image(ROOT/'reports/kk-screenshots/home-1440.png','4-сурет — Қазақша негізгі бет, токенсіз оқшауланған тест режимі.',7.1),
 image(ROOT/'reports/kk-screenshots/for-you-1440.png','5-сурет — Жеке ұсынымдар және модель селекторы, тест аккаунты.',7.1),
 p('Пайдаланушы тіркеліп, сүйікті жанрларын таңдайды және таныс фильмдерге баға қояды. Карточкадағы жалпы баға MovieLens тарихына, жеке болжам таңдалған әдіске негізделеді. «Неге осы фильм» түсіндірмесі бөлек ашылады; ойдан шығарылған сәйкестік пайыздары қолданылмайды.'),
 p('Скриншоттар нақты интерфейс тестінен алынған. Оларда TMDB жоқ кездегі постерлердің бейтарап орынбасарлары көрсетілген; каталог атаулары MovieLens-тен келеді. Метадеректер қолжетімді болғанда олар орысша атаулар мен нақты постерлерге ауысады. Бұл суреттер TMDB-ден қазақша мәтіннің жаңадан жүктелгенін немесе сыртқы API сәтті жұмыс істегенін дәлелдемейді.'),
])

page('13. TMDB және қазақша локализация',[
 p('TMDB API v3 фильмдер туралы қосымша мәліметтер береді [7]. Сәйкестендіру атау бойынша іздеумен емес, links.csv ішіндегі нақты tmdb_id арқылы орындалады. MovieLens ID мен тарихи бағалар сақталады; TMDB vote_average негізгі рейтингтің орнына қолданылмайды.'),
 table(['Мәлімет','Іске асыру'],[
 ['Атаулар','Орысша title_ru және original_title сақталады'],
 ['Сипаттама','translations ішінде kk бар болса басым; болмаса ru, одан кейін en'],
 ['Көрнекілік','Ресми CDN-дегі постер және backdrop, 2:3 карточкалар'],
 ['Қосымша','Премьера күні, ұзақтығы, режиссер және актерлер'],
 ['Кэш','SQLite; 30 күн; бір фондық кезек, ең көбі 64 тапсырма'],
 ['Сұраулар','Әдепкі аралық 0.3 с; timeout 4 с; TLS тексеруі қосулы'],
 ],'13-кесте — Метадеректерді алу тәртібі'),
 p('Read Access Token тек Backend .env файлында TMDB_ACCESS_TOKEN ретінде сақталады. Браузерге токен берілмейді. 429 жауабында Retry-After ескеріледі; 404 жеті күнге кэштеледі. Желі қатесі кезінде бұрынғы деректер жоғалмайды. Алдын ала жүктеу скрипті әдепкіде 400, бір іске қосуда ең көбі 500 фильм өңдейді.'),
 p('2026 жылғы 2 желтоқсанда 400 танымал фильмге метадеректер сәтті жүктелген. 8 желтоқсандағы сақталған жергілікті күйде 425 метадерек жазбасы, 425 постер және 424 backdrop бар. Бұлар кэш туралы өлшемдер; каталогтың барлық 9 742 фильмі жаңартылды дегенді білдірмейді.'),
 p('Интерфейс тілі — қазақша. Қазақша сипаттама TMDB-де жоқ болса, бастапқы мәтін «Сипаттама орыс тілінде» немесе «Сипаттама ағылшын тілінде» белгісімен көрсетіледі. Қазіргі тексерілген кэште қазақша сипаттамалар жоқ; автоматты аударма API қолданылмайды. 8 желтоқсанда сыртқы TMDB/CDN тексеруі желілік/TLS қателерімен шектелген.'),
 p('«Жоба туралы» бетінде ресми логотип пен міндетті ескерту бар: This product uses the TMDB API but is not endorsed or certified by TMDB. MovieLens оқыту деректерінің көзі ретінде бөлек көрсетіледі.'),
])

page('14. Тестілеу және қауіпсіздік',[
 p('Төмендегі нәтижелер 2026 жылғы 8 желтоқсанда локализация кезеңінде орындалған тексерулерден алынған. Құжат дайындау жаңа оқыту немесе жеке тест нәтижелерін ойдан есептеу болып табылмайды. Бұрынғы кезең есептеріндегі 44/45 тест саны ағымдағы қорытындымен шатастырылмайды.'),
 table(['Тексеру','Нәтиже / қамту'],[
 ['Python: ML + Backend','63 тест өтті; leakage, timestamps, feature schema, API, TMDB кэші'],
 ['Frontend unit','22 тест өтті; басқару элементтері, API қателері және тіл белгілері'],
 ['TypeScript / ESLint / build','Тексерулер мен production build сәтті'],
 ['Playwright негізгі сценарийлері','3 өтті: аккаунт, бағалар, 6 модель, тізімдер, іздеу, ML Lab/Demo'],
 ['Playwright live TMDB','1 өткізіліп жіберілді: расталған сыртқы CDN/желі/TLS қолжетімсіздігі'],
 ['Alembic / артефакт тұтастығы','Схема сәйкес; 15 бастапқы артефакт SHA-256 өзгермеген'],
 ],'14-кесте — Соңғы сақталған тексеру нәтижелері'),
 p('Playwright үшін бөлек уақытша SQLite базасы пайдаланылады. Негізгі сценарийлер TMDB токенінсіз орындалады. Экран ені 1920, 1440, 768 және 390 пиксельде қаралып, горизонталь артық шығу тексерілген; 19 қазақша интерфейс скриншоты сақталған. Сыртқы API-дің сәтсіздігі қолданбаның ішкі тестін сәтті өтті деп көрсетуге қолданылмайды.'),
 h('Қауіпсіздік шаралары'),
 p('Парольдер Argon2id хэштері ретінде сақталады. JWT тек браузер қойындысының жадында болады; бетті жаңартқанда қайта кіру қажет. Refresh token іске асырылмаған. CORS нақты жергілікті origin тізімімен шектеледі; сұрау көлемі, Top-N, авторизация жиілігі және бір мезгілдегі inference санына шектеулер қойылған.'),
 p('TLS өшірілмейді және құпия кілттер есепке енгізілмейді. Локалдық auth limiter мен кезек бір процесс шегінде жұмыс істейді. Интернетке ашық орналастыру үшін бөлек орналастыру, мониторинг, HTTPS және операциялық қауіпсіздік тексерулері қажет.'),
])

page('Қорытынды',[
 p('CineMatch жобасында MovieLens деректеріне негізделген алты ұсыным әдісі салыстырылып, олардың сақталған модельдері толық веб-қосымшаға біріктірілді. Пайдаланушы тіркеліп, фильмді бағалап, жеке ұсыным алып, таңдаулы мен көру тізімін жүргізе алады. Жүйе CPU ортасына бейімделген және негізгі жұмыс үшін TMDB қолжетімділігіне тәуелді емес.'),
 p('Тәжірибеде XGBoost rating RMSE бойынша, ал MLP test NDCG@10 бойынша жоғары нәтиже көрсетті. MLP сирек белгілерге байланысты шамадан тыс болжамдар мәселесі анықталып, масштабтау мен профильді есептеу жолдары түзетілді. Ridge OLS-ке өте жақын нәтиже берді; Content-Based базалық танымалдықтан төмен болды. Барлық жаңа әдіс метриканы жақсартады деген қорытынды жасалмайды.'),
 p('Ablation жекелендірудің әсері барлық модель мен кезеңде бірдей емес екенін көрсетті. Cold start талдауы көбірек ерте баға әрқашан аз қате бермейтінін көрсетті. Әртүрлі ұсыным тізімдерінің болуы релеванттылық сапасының дербес дәлелі емес.'),
 h('Шектеулер'),
 p('Бұрын қаралған test тәуелсіз бақылау емес. Cold талдауы 10 пайдаланушымен шектелген. Observed-candidate reranking толық каталогтан іздеу сапасын өлшемейді. Тарихи MovieLens қазіргі аудиторияны толық сипаттамайды; жаңа бағалар салмақтарды қайта үйретпей, тек жеке профильді жаңартады. TMDB аудармалары мен суреттерінің болуы сыртқы сервиске тәуелді.'),
 h('Әрі қарай дамыту'),
 p('Келесі кезеңде шын мәнінде пайдаланылмаған уақыттық бақылау жинағын дайындау, кеңірек cold cohort құру және пайдаланушымен бақыланатын сапалық тест жүргізу орынды. Жұмыс істейтін ағымдағы үлгіні сақтай отырып, мониторинг, өндірістік орналастыру және қазақша контент сапасын бақылау қосылуы мүмкін. Бұл бағыттар жоспар ретінде берілген, іске асырылған нәтиже ретінде көрсетілмейді.'),
])

references=[
 '[1] GroupLens. MovieLens Latest Small. https://grouplens.org/datasets/movielens/latest/ (қаралған күні: 08.12.2026). Нақты сандық талдау — жобада сақталған CSV көшірмесі.',
 '[2] scikit-learn. Ridge API documentation. https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html',
 '[3] scikit-learn. MLPRegressor API documentation. https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPRegressor.html',
 '[4] XGBoost. Python API Reference. https://xgboost.readthedocs.io/en/stable/python/python_api.html',
 '[5] FastAPI. Official documentation. https://fastapi.tiangolo.com/',
 '[6] React. Official documentation. https://react.dev/',
 '[7] TMDB. Application authentication, languages and API documentation. https://developer.themoviedb.org/docs/authentication-application ; https://developer.themoviedb.org/docs/languages',
 '[8] Жобаның сандық нәтижелері: reports/metrics.json, experiments.json, selection.json, split.json, eda.json, pca.json және diagnostics.json.',
 '[9] Бастапқы нұсқа: baseline_v1/reports/metrics.json және baseline_v1/manifest.json. Қайта талдау: reports/improvement_report.md.',
 '[10] Қолданба кезеңдері: FRONTEND_REPORT.md, TMDB_REPORT.md және LOCALIZATION_REPORT.md. Бұрынғы кезең сипаттамалары тарихи контексте пайдаланылады.',
 '[11] Тексеру дәлелдері: reports/frontend_e2e.json, tmdb_integrity.json, tmdb_preserved_artifacts.json, kk_live_verification.json және reports/kk-screenshots/.',
]
page('Пайдаланылған дереккөздер',[p(ref) for ref in references])

page('Қосымша: іске қосу және нәтижелерді тексеру',[
 p('Командалар CineMatch каталогынан орындалады. Модельдер алдын ала сақталған болуы тиіс; интерфейсті іске қосу үшін қайта оқыту қажет емес.'),
 formula('.\\.venv\\Scripts\\python.exe -m alembic upgrade head'),
 formula('.\\.venv\\Scripts\\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000'),
 formula('.\\frontend\\run.cmd run dev'),
 p('Frontend: http://127.0.0.1:5173. Backend: http://127.0.0.1:8000. Swagger: /docs. Дайындық: /api/health. TMDB кэшінің күйі: /api/tmdb/status.'),
 table(['Файл немесе каталог','Мақсаты'],[
 ['ml/feature_engineering.py','Ортақ уақыттық белгілер және профиль'],
 ['ml/train.py; ml/evaluate.py','Оқыту және бірдей бағалау хаттамасы'],
 ['models/*.joblib','Сақталған модельдер мен түрлендірулер'],
 ['backend/app/','API, қауіпсіздік, MLRuntime және метадерек кэші'],
 ['backend/migrations/','SQLite схемасының нұсқалары'],
 ['frontend/src/','Қазақша интерфейс пен клиенттік API'],
 ['tests/; backend/tests/; frontend/tests/','ML, Backend және браузер тесттері'],
 ],'15-кесте — Есепті кодпен салыстыруға арналған негізгі файлдар'),
 p('Python тексеруі: python -m pytest tests backend/tests -q. Frontend тексерулері: run test, run lint, run typecheck, run build және run test:e2e. Сыртқы live-тест үшін негізгі Backend/Frontend және кэш қажет; желі/TLS қатесі расталса, себебі жазылып, тест өткізіледі.'),
 p('Есептегі кестелер сақталған JSON файлдарынан автоматты алынды. Құжаттың дереккөздері мен SHA-256 мәндері report_sources.json файлында тіркеледі. Титул бетіндегі орындаушы, топ және жетекші өрістері нақты мәлімет берілмегендіктен бос қалдырылды.'),
])

assert len(pages)==20
(OUT/'report_content.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')

source_paths=[ROOT/'reports'/f'{name}.json' for name in ['metrics','diagnostics','experiments','eda','split','demo','selection','frontend_e2e','tmdb_integrity','kk_live_verification']]
source_paths.extend([ROOT/'LOCALIZATION_REPORT.md',ROOT/'TMDB_REPORT.md',ROOT/'baseline_v1/reports/metrics.json'])
(OUT/'report_sources.json').write_text(json.dumps({'as_of':'2026-12-08','training_performed_for_report':False,'sources':{str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths if path.exists()}},indent=2),encoding='utf-8')

doc=Document()
section=doc.sections[0]
section.page_width=Cm(21);section.page_height=Cm(29.7)
section.top_margin=Cm(2);section.bottom_margin=Cm(2)
section.left_margin=Cm(2.5);section.right_margin=Cm(2)
normal=doc.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(12)
normal.paragraph_format.line_spacing=1.25
normal.paragraph_format.space_after=Pt(7)
normal.paragraph_format.first_line_indent=Cm(.8)
normal.paragraph_format.widow_control=True
for sty,size in [('Title',22),('Heading 1',15),('Heading 2',12)]:
    style=doc.styles[sty];style.font.name='Times New Roman';style.font.size=Pt(size);style.font.color.rgb=RGBColor(0,0,0)
    style.paragraph_format.first_line_indent=Cm(0)
    style.paragraph_format.space_after=Pt(10)
    style.paragraph_format.space_before=Pt(5)

lang=OxmlElement('w:lang');lang.set(qn('w:val'),'kk-KZ');normal.element.get_or_add_rPr().append(lang)
footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
section.different_first_page_header_footer=True
doc.core_properties.title='CineMatch: фильмдерді жекелендіріп ұсыну жүйесі'
doc.core_properties.subject='Қазақша жобалық есеп'
doc.core_properties.author='CineMatch жобасы'

def no_split(row):
    props=row._tr.get_or_add_trPr();props.append(OxmlElement('w:cantSplit'))

for index,pg in enumerate(pages):
    if index:doc.add_page_break()
    if pg['kind']=='cover':
        title=doc.add_paragraph('CineMatch',style='Title');title.alignment=WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_before=Pt(110)
        for j,block in enumerate(pg['blocks']):
            para=doc.add_paragraph(block['text']);para.alignment=WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.first_line_indent=Cm(0)
            para.paragraph_format.space_after=Pt(24 if j<2 else 14)
            if j<2:
                for run in para.runs:run.bold=True;run.font.size=Pt(16 if j==0 else 17)
        continue
    doc.add_heading(pg['title'],level=1)
    for block in pg['blocks']:
        typ=block['type']
        if typ=='h':doc.add_heading(block['text'],level=2)
        elif typ in ['p','formula']:
            para=doc.add_paragraph(block['text'])
            para.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY if typ=='p' else WD_ALIGN_PARAGRAPH.CENTER
            if '\n' in block['text']:para.paragraph_format.line_spacing=1.1;para.paragraph_format.space_after=Pt(3)
            if typ=='formula':
                para.paragraph_format.first_line_indent=Cm(0)
                for run in para.runs:run.font.size=Pt(10.5)
        elif typ=='table':
            para=doc.add_paragraph(block['caption']);para.paragraph_format.first_line_indent=Cm(0)
            for run in para.runs:run.italic=True;run.font.size=Pt(10)
            tbl=doc.add_table(rows=1,cols=len(block['headers']));tbl.style='Table Grid'
            for cell,value in zip(tbl.rows[0].cells,block['headers']):cell.text=str(value)
            repeat=OxmlElement('w:tblHeader');tbl.rows[0]._tr.get_or_add_trPr().append(repeat)
            for values in block['rows']:
                row=tbl.add_row()
                for cell,value in zip(row.cells,values):cell.text=str(value)
            for row_index,row in enumerate(tbl.rows):
                no_split(row)
                for cell in row.cells:
                    for para in cell.paragraphs:
                        para.paragraph_format.first_line_indent=Cm(0);para.paragraph_format.space_after=Pt(2)
                        para.paragraph_format.line_spacing=1.0
                        for run in para.runs:run.font.size=Pt(9.5);run.bold=row_index==0
                    if row_index==0:
                        shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E9EDF2');cell._tc.get_or_add_tcPr().append(shade)
        elif typ=='image':
            para=doc.add_paragraph();para.alignment=WD_ALIGN_PARAGRAPH.CENTER;para.paragraph_format.first_line_indent=Cm(0)
            if block['height_cm']:
                pic=para.add_run().add_picture(block['path'],width=Cm(16.2),height=Cm(block['height_cm']))
                width,height=Image.open(block['path']).size
                visible_height=width*block['height_cm']/16.2
                crop=OxmlElement('a:srcRect');crop.set('b',str(round(100000*max(0,1-visible_height/height))))
                fill=pic._inline.graphic.graphicData.pic.blipFill
                fill.insert(1,crop)
            else:para.add_run().add_picture(block['path'],width=Cm(16.2))
            para=doc.add_paragraph(block['caption']);para.alignment=WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.first_line_indent=Cm(0)
            for run in para.runs:run.italic=True;run.font.size=Pt(9.5)

docx_path=OUT/'CineMatch_Esep_KK.docx'
doc.save(docx_path)

def render_block(b):
    if b['type']=='p':return '<p>'+html.escape(b['text']).replace('\n','<br>')+'</p>'
    if b['type']=='h':return '<h2>'+html.escape(b['text'])+'</h2>'
    if b['type']=='formula':return '<p class="formula">'+html.escape(b['text'])+'</p>'
    if b['type']=='table':
        heads=''.join('<th>'+html.escape(str(c))+'</th>' for c in b['headers'])
        rows=''.join('<tr>'+''.join('<td>'+html.escape(str(c))+'</td>' for c in r)+'</tr>' for r in b['rows'])
        return '<div class="table-wrap"><div class="caption">'+html.escape(b['caption'])+'</div><table><thead><tr>'+heads+'</tr></thead><tbody>'+rows+'</tbody></table></div>'
    if b['type']=='image':
        url=Path(b['path']).as_uri()
        style=' style="height:'+str(b['height_cm']*10)+'mm;object-fit:cover;object-position:top"' if b['height_cm'] else ''
        return '<figure><img src="'+url+'"'+style+'><figcaption>'+html.escape(b['caption'])+'</figcaption></figure>'
    raise ValueError(b)

css='''@page{size:A4;margin:18mm 20mm 18mm 25mm}*{box-sizing:border-box}body{font-family:"Times New Roman",serif;font-size:12pt;line-height:1.25;color:#111;margin:0}section.report-page{break-after:page}section.report-page:last-child{break-after:auto}h1{font-size:15pt;margin:0 0 14pt;font-weight:bold;break-after:avoid}h2{font-size:12pt;margin:12pt 0 6pt;break-after:avoid}p{text-align:justify;text-indent:8mm;margin:0 0 8pt;orphans:3;widows:3;overflow-wrap:anywhere}.formula{text-align:center;text-indent:0;font-size:10.5pt;margin:9pt 0}.caption{font-size:10pt;font-style:italic;margin:8pt 0 5pt}.table-wrap{break-inside:avoid;margin:8pt 0 12pt}table{border-collapse:collapse;width:100%;font-size:9.5pt;line-height:1.12}th,td{border:1px solid #747b84;padding:5px 6px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#e9edf2}tr{break-inside:avoid}figure{margin:10pt 0 12pt;break-inside:avoid}figure img{width:100%;display:block}figcaption{text-align:center;font-size:9.5pt;font-style:italic;margin-top:5pt}.cover{text-align:center;padding-top:32mm}.cover h1{font-size:28pt;margin-bottom:20mm}.cover p{text-align:center;text-indent:0;margin-bottom:10mm}.cover p:nth-child(2),.cover p:nth-child(3){font-size:16pt;font-weight:bold}.cover p:nth-child(4){margin-top:18mm}@media screen{body{background:#d8dce2;padding:25px 0}.report-page{background:white;width:210mm;min-height:297mm;margin:0 auto 25px;padding:18mm 20mm 18mm 25mm;box-shadow:0 3px 14px #0002}}'''
body=''.join('<section class="report-page '+pg['kind']+'" data-page="'+str(i+1)+'"><h1>'+html.escape(pg['title'])+'</h1>'+''.join(render_block(b) for b in pg['blocks'])+'</section>' for i,pg in enumerate(pages))
(OUT/'CineMatch_Esep_KK.html').write_text('<!doctype html><html lang="kk"><meta charset="utf-8"><title>CineMatch — жобалық есеп</title><style>'+css+'</style><body>'+body+'</body></html>',encoding='utf-8')
text='\n'.join(pg['title']+'\n'+'\n'.join(b.get('text',b.get('caption','')) for b in pg['blocks']) for pg in pages)
print(json.dumps({'docx':str(docx_path),'logical_pages':len(pages),'words_approx':len(text.split()),'source_count':len(source_paths)},ensure_ascii=False))
