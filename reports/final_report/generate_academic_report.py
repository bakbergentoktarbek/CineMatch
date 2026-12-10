"""Academic Word edition using the user's ARK cover as a read-only template."""
from copy import deepcopy
from pathlib import Path
import hashlib
import html
import json
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
ARK=ROOT.parent.parent/'ARK'
template_path=next(p for p in ARK.rglob('*.docx') if '_10_' in p.name and '.deps' not in str(p))
template_hash=hashlib.sha256(template_path.read_bytes()).hexdigest()
template=Document(template_path)
original=json.loads((OUT/'report_content.json').read_text(encoding='utf-8'))
metrics=json.loads((ROOT/'reports/metrics.json').read_text(encoding='utf-8'))
diag=json.loads((ROOT/'reports/diagnostics.json').read_text(encoding='utf-8'))
baseline=json.loads((ROOT/'baseline_v1/reports/metrics.json').read_text(encoding='utf-8'))
labels={'popularity':'Popularity','content':'Content-Based','linear':'Linear Regression','ridge':'Ridge','mlp':'MLP','xgboost':'XGBoost'}
fmt=lambda value:f'{value:.4f}'

def para(text):return {'type':'p','text':text}
def blocks(index):return deepcopy(original[index-1]['blocks'])

sections=[]
def add(title,level,content):
    sections.append({'title':title,'level':level,'blocks':content})

intro=blocks(3)
intro[-1]=para('Жұмыстың нәтижесі — офлайн оқыту, салыстырмалы эксперименттер және пайдаланушыға арналған веб-қосымша біріктірілген жүйе. Талдау сақталған артефактілер мен нақты тексеру нәтижелеріне негізделеді. Веб-қосымшаны әзірлеу және локализациялау кезеңдерінде модель салмақтары өзгертілмеген.')
add('КІРІСПЕ',1,intro)
add('1 ҰСЫНЫМ ЖҮЙЕСІНІҢ ТЕОРИЯЛЫҚ НЕГІЗДЕРІ ЖӘНЕ ДЕРЕКТЕР',1,[])
add('1.1 Ұсыным есебінің қойылымы',2,[
 para('Пайдаланушыға фильм ұсыну міндетінде жалпы танымалдық пен жеке талғамды ажырату қажет. Бірінші жағдайда фильмнің тарихи орташа бағасы жеткілікті болуы мүмкін; екінші жағдайда сол пайдаланушының өткен бағалары мен фильм мазмұны ескеріледі. CineMatch осы екі жағдайды бірдей дерек пен бағалау хаттамасында салыстырады.'),
 para('Жүйедегі негізгі айнымалы — пайдаланушының фильмге қоятын жұлдыздық бағасы. Регрессор осы бағаны болжайды, ал ұсыным модулі кандидаттарды болжам бойынша реттейді. ID мәндері сәйкестендіру үшін пайдаланылады; оларды сандық реті бар белгі деп қарастыруға болмайды. Пайдаланушының бұрын бағаланған фильмдері жаңа ұсыным тізімінен шығарылады.'),
 para('Рейтинг қатесі мен тізім реттілігінің сапасы әртүрлі ұғымдар болып табылады. Сондықтан MAE, MSE, RMSE және R² көрсеткіштерімен қатар Precision@10, Recall@10 және NDCG@10 қолданылады. Релеванттылық тек белгілі бағалардан анықталады: бағаланбаған фильм пайдаланушыға ұнамаған деп белгіленбейді.'),
])
data=blocks(4);data[0]['text']=data[0]['text'].replace('[1]','[1, 12]')
add('1.2 MovieLens деректерін зерттеу',2,data)
methods=blocks(8)
for b in methods:
    if b['type']=='h':b['text']=re.sub(r'^5\.\d+\.\s*','',b['text'])
    if b['type']=='p':b['text']=b['text'].replace('қолданады [4]','қолданады [4, 13]')
add('1.3 Қолданылған ұсыным әдістері',2,methods)

add('2 МАШИНАЛЫҚ ОҚЫТУ МОДЕЛЬДЕРІ ЖӘНЕ ЭКСПЕРИМЕНТТЕР',1,[])
for title,index in [
 ('2.1 Белгілерді құру және алдын ала өңдеу',6),
 ('2.2 Уақыттық бөлу және дерек ағып кетуінен қорғаныс',7),
 ('2.3 MLP диагностикасы және гиперпараметрлерді таңдау',9),
 ('2.4 Бағалау хаттамасы және метрикалар',10),
 ('2.5 Модельдерді салыстыру нәтижелері',11),
 ('2.6 Жекелендіруді ablation арқылы тексеру',12),
 ('2.7 Cold start және ұсыным тізімдерінің қасиеттері',13),
]:add(title,2,blocks(index))
stability=[]
for key in ['ridge','mlp','xgboost']:
    item=diag['seed_stability'][key]
    stability.append([labels[key],fmt(item['RMSE_mean']),fmt(item['RMSE_std']),fmt(item['mean_prediction_std_across_seeds'])])
add('2.8 Нәтижелердің тұрақтылығы',2,[
 para('Негізгі конфигурациялар үшін 42, 7 және 123 кездейсоқ тұқымдарымен шектеулі тұрақтылық тексеруі жүргізілген. Гиперпараметрлер осы нәтижелердің ішінен ең жақсы seed-ті таңдау арқылы өзгертілмеген. Ridge детерминирленген модель ретінде салыстыру қызметін атқарады.'),
 {'type':'table','headers':['Модель','Орташа Val. RMSE','RMSE std','Болжамның орташа std'],'rows':stability,'caption':'Тұрақтылық нәтижелері: сақталған үш seed тәжірибесі'},
 para('MLP және XGBoost нәтижелерінің өзгерісі шағын, бірақ нөл емес. Үш қайталау бүкіл аудитория үшін сенімділік интервалын есептеуге жеткіліксіз. Уақыттық holdout пен seed тексеруі әртүрлі өзгеріс көздерін сипаттайды; олардың ешқайсысы бұрын қаралған test-ті жаңа тәуелсіз бақылауға айналдырмайды.'),
])

add('3 ВЕБ-ЖҮЙЕНІ ЖОБАЛАУ ЖӘНЕ ІСКЕ АСЫРУ',1,[])
add('3.1 Бағдарламалық архитектура',2,blocks(5))
add('3.2 Backend және дерекқордың логикалық моделі',2,blocks(14))
frontend=blocks(15)
for b in frontend:
    if b['type']=='image':b['height_cm']=8.8 if 'home-' in b['path'] else 11.0
add('3.3 Frontend және пайдаланушы сценарийлері',2,frontend)
add('3.4 TMDB интеграциясы және қазақша локализация',2,blocks(16))

add('4 ТЕСТІЛЕУ ЖӘНЕ ЖҮЙЕНІҢ ШЕКТЕУЛЕРІ',1,[])
tests=blocks(17);split_index=next(i for i,b in enumerate(tests) if b.get('text')=='Қауіпсіздік шаралары')
add('4.1 Функционалдық және автоматтандырылған тексерулер',2,tests[:split_index])
add('4.2 Ақпараттық қауіпсіздік',2,tests[split_index+1:])
conclusion=blocks(18)
lim_index=next(i for i,b in enumerate(conclusion) if b.get('text')=='Шектеулер')
future_index=next(i for i,b in enumerate(conclusion) if b.get('text')=='Әрі қарай дамыту')
add('4.3 Нәтижелерді түсіндіру шектеулері',2,conclusion[lim_index+1:future_index])
add('ҚОРЫТЫНДЫ',1,conclusion[:lim_index]+conclusion[future_index:])
refs=blocks(19)+[
 para('[12] Harper F. M., Konstan J. A. The MovieLens Datasets: History and Context // ACM Transactions on Interactive Intelligent Systems. 2015. Vol. 5, No. 4. Article 19. DOI: 10.1145/2827872.'),
 para('[13] Chen T., Guestrin C. XGBoost: A Scalable Tree Boosting System // Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. 2016. P. 785–794. DOI: 10.1145/2939672.2939785. https://arxiv.org/abs/1603.02754'),
]
add('ПАЙДАЛАНЫЛҒАН ӘДЕБИЕТТЕР',1,refs)
appendix=blocks(20)
appendix[-1]=para('Есеп кестелері сақталған JSON нәтижелерінен алынған. Дереккөз файлдары мен олардың SHA-256 мәндері report_sources.json ішінде тіркелген. Титулдық мәліметтер ARK қалтасындағы бұрынғы есептердің үлгісі бойынша рәсімделді.')
add('ҚОСЫМША А. ІСКЕ ҚОСУ ЖӘНЕ ҚАЙТА ТЕКСЕРУ',1,appendix)
order=list(labels)
add('ҚОСЫМША Ә. МОДЕЛЬДЕРДІҢ ТОЛЫҚ МЕТРИКАЛАРЫ',1,[
 para('Кестелер бұрын қаралған Test жиыны бойынша сақталған нәтижелерді толықтырады. Бұл көрсеткіштер гиперпараметрлерді қайта таңдауға пайдаланылмаған. Дөңгелектеу төрт ондық таңбаға дейін орындалған.'),
 {'type':'table','headers':['Әдіс','MAE','MSE','RMSE','R²'],
  'rows':[[labels[k],*[fmt(metrics['models'][k]['test'][m]) for m in ['MAE','MSE','RMSE','R2']]] for k in order],
  'caption':'Бұрын қаралған Test: рейтингті болжау көрсеткіштері'},
 {'type':'table','headers':['Әдіс','Precision@10','Recall@10','NDCG@10'],
  'rows':[[labels[k],*[fmt(metrics['models'][k]['test'][m]) for m in ['Precision@10','Recall@10','NDCG@10']]] for k in order],
  'caption':'Бұрын қаралған Test: observed-candidate reranking көрсеткіштері'},
 {'type':'table','headers':['Әдіс','Test RMSE v1','Test RMSE v2','NDCG v1','NDCG v2'],
  'rows':[[labels[k],fmt(baseline['models'][k]['test']['RMSE']) if k in baseline['models'] else '—',fmt(metrics['models'][k]['test']['RMSE']),fmt(baseline['models'][k]['test']['NDCG@10']) if k in baseline['models'] else '—',fmt(metrics['models'][k]['test']['NDCG@10'])] for k in order],
  'caption':'Бастапқы және жаңартылған нұсқаларды сипаттамалық салыстыру'},
])

# Normalize numbering after grouping sections; captions remain in reading order.
table_number=image_number=0
for s in sections:
    for b in s['blocks']:
        if b['type']=='table':
            table_number+=1;b['caption']=f'{table_number}-кесте – '+re.sub(r'^\d+-кесте\s*[—–-]\s*','',b['caption'])
        if b['type']=='image':
            image_number+=1;b['caption']=f'{image_number}-сурет – '+re.sub(r'^\d+-сурет\s*[—–-]\s*','',b['caption'])

doc=Document()
sec=doc.sections[0];source_sec=template.sections[0]
for attr in ['page_width','page_height','top_margin','bottom_margin','left_margin','right_margin']:
    setattr(sec,attr,getattr(source_sec,attr))
normal=doc.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(14)
pf=normal.paragraph_format;pf.line_spacing=1.0;pf.space_before=Pt(0);pf.space_after=Pt(0)
pf.first_line_indent=Cm(1.25);pf.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;pf.widow_control=True
for name in ['Title','Heading 1','Heading 2','Heading 3']:
    sty=doc.styles[name];sty.font.name='Times New Roman';sty.font.size=Pt(14);sty.font.bold=True;sty.font.color.rgb=RGBColor(0,0,0)
    sty.paragraph_format.first_line_indent=Cm(0);sty.paragraph_format.space_before=Pt(12);sty.paragraph_format.space_after=Pt(8)
    sty.paragraph_format.keep_with_next=True
doc.styles['Heading 1'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
doc.styles['Heading 1'].paragraph_format.page_break_before=True
for level in [1,2]:
    name=f'TOC {level}'
    sty=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    sty.font.name='Times New Roman';sty.font.size=Pt(14);sty.font.color.rgb=RGBColor(0,0,0)
    sty.paragraph_format.first_line_indent=Cm(0);sty.paragraph_format.left_indent=Cm(.7 if level==2 else 0)
    sty.paragraph_format.line_spacing=1.0;sty.paragraph_format.space_after=Pt(3)
lang=OxmlElement('w:lang');lang.set(qn('w:val'),'kk-KZ');normal.element.get_or_add_rPr().append(lang)
update=OxmlElement('w:updateFields');update.set(qn('w:val'),'true');doc.settings.element.append(update)
sec.different_first_page_header_footer=True
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER;footer.paragraph_format.first_line_indent=Cm(0)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)

# Copy only the cover paragraphs; no unrelated assignment media or content.
cover_paragraphs=[]
for index,source in enumerate(template.paragraphs[:15]):
    el=deepcopy(source._p);doc.element.body.insert(len(doc.element.body)-1,el)
    from docx.text.paragraph import Paragraph
    p=Paragraph(el,doc._body)
    if index in [5,7]:
        p.clear()
        run=p.add_run('Жобалық жұмыс' if index==5 else 'Тақырыбы: «CineMatch — машиналық оқыту негізіндегі фильмдерді жекелендіріп ұсыну веб-жүйесі»')
        if index==5:run.bold=True;run.font.size=Pt(16)
    cover_paragraphs.append(p)

doc.add_page_break()
p=doc.add_paragraph('АҢДАТПА');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
for run in p.runs:run.bold=True
for b in original[1]['blocks'][:2]:doc.add_paragraph(b['text'])
doc.add_page_break()
p=doc.add_paragraph('МАЗМҰНЫ');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
for run in p.runs:run.bold=True

# A real TOC field, with readable cached headings rather than invented page numbers.
# Word recalculates the field and page references on opening/updating the document.
start=doc.add_paragraph();start.paragraph_format.first_line_indent=Cm(0)
run=start.add_run();begin=OxmlElement('w:fldChar');begin.set(qn('w:fldCharType'),'begin');begin.set(qn('w:dirty'),'true');run._r.append(begin)
run=start.add_run();instr=OxmlElement('w:instrText');instr.set(qn('xml:space'),'preserve');instr.text=' TOC \\o "1-2" \\h \\z \\u ';run._r.append(instr)
run=start.add_run();sep=OxmlElement('w:fldChar');sep.set(qn('w:fldCharType'),'separate');run._r.append(sep)
for s in sections:
    p=doc.add_paragraph(s['title']);p.paragraph_format.first_line_indent=Cm(0)
    p.paragraph_format.left_indent=Cm(.7 if s['level']==2 else 0)
    p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1.0
    for r in p.runs:r.font.size=Pt(14);r.bold=s['level']==1
end=doc.add_paragraph();end.paragraph_format.first_line_indent=Cm(0)
run=end.add_run();fld=OxmlElement('w:fldChar');fld.set(qn('w:fldCharType'),'end');run._r.append(fld)

content_width=sec.page_width-sec.left_margin-sec.right_margin
width_cm=content_width/360000
for s in sections:
    doc.add_heading(s['title'],level=s['level'])
    for b in s['blocks']:
        typ=b['type']
        if typ=='h':doc.add_heading(b['text'],level=3)
        elif typ=='p':
            p=doc.add_paragraph(b['text'])
            if s['title']=='ПАЙДАЛАНЫЛҒАН ӘДЕБИЕТТЕР':
                p.paragraph_format.first_line_indent=Cm(-.8);p.paragraph_format.left_indent=Cm(.8);p.paragraph_format.space_after=Pt(6)
        elif typ=='formula':
            p=doc.add_paragraph(b['text']);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.space_before=Pt(6);p.paragraph_format.space_after=Pt(6)
            if s['title'].startswith('ҚОСЫМША А'):
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs:r.font.name='Consolas';r.font.size=Pt(10)
        elif typ=='table':
            p=doc.add_paragraph(b['caption']);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.space_before=Pt(8);p.paragraph_format.space_after=Pt(6);p.paragraph_format.keep_with_next=True
            for r in p.runs:r.font.size=Pt(12)
            t=doc.add_table(rows=1,cols=len(b['headers']));t.style='Table Grid'
            for c,value in zip(t.rows[0].cells,b['headers']):c.text=str(value)
            repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
            for values in b['rows']:
                row=t.add_row()
                for c,value in zip(row.cells,values):c.text=str(value)
            for i,row in enumerate(t.rows):
                row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
                for c in row.cells:
                    for p in c.paragraphs:
                        p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.LEFT
                        p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(2);p.paragraph_format.line_spacing=1.0
                        for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(12);r.bold=i==0
                    if i==0:
                        shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'F2F2F2');c._tc.get_or_add_tcPr().append(shade)
            doc.add_paragraph().paragraph_format.space_after=Pt(3)
        elif typ=='image':
            p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.keep_with_next=True;p.paragraph_format.space_before=Pt(8)
            if b['height_cm']:
                pic=p.add_run().add_picture(b['path'],width=content_width,height=Cm(b['height_cm']))
                w,h=Image.open(b['path']).size;crop=OxmlElement('a:srcRect')
                crop.set('b',str(round(100000*max(0,1-(w*b['height_cm']/width_cm)/h))))
                pic._inline.graphic.graphicData.pic.blipFill.insert(1,crop)
            else:p.add_run().add_picture(b['path'],width=content_width)
            p=doc.add_paragraph(b['caption']);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.space_after=Pt(8)
            for r in p.runs:r.font.size=Pt(12)

doc.core_properties.title='CineMatch: машиналық оқыту негізіндегі фильмдерді ұсыну веб-жүйесі'
doc.core_properties.author='Тоқтарбек Бакберген'
doc.core_properties.subject='Алгоритмдер – кеңейтілген курс I. Жобалық жұмыс есебі.'
path=OUT/'CineMatch_Esep_KK_Academic.docx';doc.save(path)
assert hashlib.sha256(template_path.read_bytes()).hexdigest()==template_hash

def block_html(b):
    esc=html.escape
    if b['type']=='p':return '<p>'+esc(b['text'])+'</p>'
    if b['type']=='h':return '<h3>'+esc(b['text'])+'</h3>'
    if b['type']=='formula':return '<p class="formula">'+esc(b['text'])+'</p>'
    if b['type']=='table':
        return '<div class="table-wrap"><div class="caption">'+esc(b['caption'])+'</div><table><thead><tr>'+''.join('<th>'+esc(str(v))+'</th>' for v in b['headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(str(v))+'</td>' for v in row)+'</tr>' for row in b['rows'])+'</tbody></table></div>'
    if b['type']=='image':
        style=' style="height:'+str(b['height_cm']*10)+'mm;object-fit:cover;object-position:top"' if b['height_cm'] else ''
        return '<figure><img src="'+Path(b['path']).as_uri()+'"'+style+'><figcaption>'+esc(b['caption'])+'</figcaption></figure>'
    raise ValueError(b)

cover_html=[]
for i,p in enumerate(cover_paragraphs):
    before=p.paragraph_format.space_before.pt if p.paragraph_format.space_before else 0
    after=p.paragraph_format.space_after.pt if p.paragraph_format.space_after else 0
    small=i in [10,12,14]
    style=f'margin:{before}pt 0 {after}pt;text-align:'+('center' if i<=7 else 'left')+f';font-size:{8 if small else 16 if i==5 else 14}pt;'
    if i in [5,6]:style+='font-weight:bold;'
    if i in [10,12]:style+='margin-left:25mm;'
    cover_html.append('<p style="'+style+'">'+html.escape(p.text)+'</p>')
css='''@page{size:A4;margin:20mm 15mm 20mm 30mm}*{box-sizing:border-box}body{font-family:"Times New Roman",serif;font-size:14pt;line-height:1;color:#000;margin:0}h1{font-size:14pt;text-align:center;margin:0 0 12pt;break-before:page;break-after:avoid;font-weight:bold}h2{font-size:14pt;margin:12pt 0 8pt;break-after:avoid}h3{font-size:14pt;margin:10pt 0 6pt;break-after:avoid}p{text-align:justify;text-indent:12.5mm;margin:0;orphans:3;widows:3;overflow-wrap:anywhere}.cover{break-after:page}.cover p{text-indent:0}.front{break-before:page;break-after:page}.toc p{text-indent:0;line-height:1.1;font-size:12pt;margin-bottom:4pt}.toc .sub{margin-left:7mm}.formula{text-indent:0;text-align:center;margin:6pt 0}.caption,figcaption{text-align:center;font-size:12pt;text-indent:0;margin:8pt 0 6pt}table{border-collapse:collapse;width:100%;font-size:12pt;line-height:1;table-layout:fixed}th,td{border:1px solid #777;padding:5px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#f2f2f2}thead{display:table-header-group}tr{break-inside:avoid}.table-wrap{margin:8pt 0 10pt}figure{break-inside:avoid;margin:8pt 0}img{display:block;width:100%}.table-wrap .caption{break-after:avoid}.chapter{break-before:page}h1.chapter{padding-top:0}.cover{min-height:245mm}a{color:#000}@media screen{body{width:165mm;margin:20px auto}}'''
toc=''.join('<p class="'+('sub' if s['level']==2 else '')+'">'+html.escape(s['title'])+'</p>' for s in sections)
body='<section class="cover">'+''.join(cover_html)+'</section><section class="front"><h1>АҢДАТПА</h1>'+''.join(block_html(b) for b in original[1]['blocks'][:2])+'</section><section class="front toc"><h1>МАЗМҰНЫ</h1>'+toc+'</section>'
body+=''.join('<h'+str(s['level'])+'>'+html.escape(s['title'])+'</h'+str(s['level'])+'>'+''.join(block_html(b) for b in s['blocks']) for s in sections)
(OUT/'CineMatch_Esep_KK_Academic.html').write_text('<!doctype html><html lang="kk"><meta charset="utf-8"><title>CineMatch — академиялық есеп</title><style>'+css+'</style><body>'+body+'</body></html>',encoding='utf-8')
(OUT/'academic_style_source.json').write_text(json.dumps({'template':str(template_path),'template_sha256':template_hash,'template_modified':False,'font':'Times New Roman','body_font_pt':14,'line_spacing':1.0,'margins_cm':{'left':sec.left_margin.cm,'right':sec.right_margin.cm,'top':sec.top_margin.cm,'bottom':sec.bottom_margin.cm},'tables':table_number,'figures':image_number,'sections':len(sections),'toc':'Word TOC field; update on opening or with F9','author':doc.core_properties.author},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'file':str(path),'tables':table_number,'figures':image_number,'sections':len(sections),'template_unmodified':True},ensure_ascii=False))
