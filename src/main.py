import sys, os, threading
from pathlib import Path
from fractions import Fraction
from PySide6.QtCore import Qt, Signal, QSettings, QTimer
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import *
import media as m

def row(*widgets):
    layout=QHBoxLayout()
    layout.setSpacing(10)
    for w in widgets:
        if isinstance(w,str): w=QLabel(w)
        if isinstance(w,int): layout.addStretch(w)
        else: layout.addWidget(w)
    return layout

def button(title,fn,primary=False):
    b=QPushButton(title)
    b.setObjectName('go' if primary else 'normal')
    b.clicked.connect(lambda:fn())
    return b

def box(items=()):
    c=QComboBox()
    c.addItems(items)
    return c

def canvas(text,h):
    l=QLabel(text)
    l.setAlignment(Qt.AlignCenter)
    l.setMinimumHeight(h)
    l.setObjectName('preview')
    return l

def show_image(widget,raw):
    pix=QPixmap()
    pix.loadFromData(raw)
    widget.setPixmap(pix.scaled(widget.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

class Window(QWidget):
    done=Signal(object,object)
    progress=Signal(str,int)
    def __init__(self):
        super().__init__()
        self.setWindowTitle('YouTube 下载助手')
        self.setWindowIcon(QIcon(str(Path(__file__).parent/'app.ico')))
        self.resize(920,750)
        self.settings=QSettings('LocalMedia','YouTubeAssistant')
        self.task=self.data=self.pic=self.out=None
        self.local={}
        self.dirs=[]
        self.actions=[]
        self.pages=[]
        self.closing=False
        self.root=QVBoxLayout(self)
        self.root.setContentsMargins(26,20,26,20)
        self.root.setSpacing(14)
        self.tabs=QTabBar()
        for title in ['视频下载','封面下载','音视频合并']: self.tabs.addTab(title)
        self.dark=QCheckBox('深色模式')
        self.dark.setChecked(self.settings.value('dark',False,type=bool))
        self.dark.toggled.connect(self.theme)
        title=QLabel('▶   YouTube 下载助手')
        title.setObjectName('title')
        self.root.addLayout(row(title,1,self.tabs,1,self.dark))
        self.addr=QWidget()
        self.link=QLineEdit()
        self.link.setPlaceholderText('粘贴 YouTube 视频、直播回放或 Shorts 链接')
        self.resolve=button('解析链接',self.parse,True)
        self.cookie_file=None
        self.auth=button('登录选项',self.login_options)
        line=row(self.link,self.auth,self.resolve)
        line.setContentsMargins(0,0,0,0)
        self.addr.setLayout(line)
        self.root.addWidget(self.addr)
        self.stack=QStackedWidget()
        self.root.addWidget(self.stack,1)
        self.video_page()
        self.cover_page()
        self.merge_page()
        self.status=QLabel('就绪')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.bar=QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.cancel=button('取消任务',self.abort)
        self.open=button('打开文件',lambda:os.startfile(self.out))
        self.folder=button('打开目录',lambda:os.startfile(self.out.parent))
        self.root.addWidget(self.bar)
        self.root.addLayout(row(self.status,1,self.open,self.folder,self.cancel))
        self.tabs.currentChanged.connect(self.switch)
        self.link.returnPressed.connect(self.parse)
        self.link.textChanged.connect(self.reset)
        self.done.connect(self.finish)
        self.progress.connect(self.update_progress)
        self.theme()
        self.reset()
        self.plan()

    def theme(self):
        dark=self.dark.isChecked()
        self.settings.setValue('dark',dark)
        bg,paper,fg,muted,edge,selected=(
            ('#111926','#1c2839','#edf3ff','#b2c2d8','#37495e','#264359') if dark else
            ('#f3f6fa','#ffffff','#192b45','#516681','#dce4ef','#d5f2f0'))
        self.setStyleSheet(f"""
        QWidget {{ font: 14px 'Microsoft YaHei UI'; color:{fg}; background:{bg}; }}
        QLabel#title {{ font-size:20px; font-weight:bold; }}
        QLineEdit,QComboBox,QSpinBox,QTableWidget,QPushButton,QLabel#preview {{
            background:{paper}; border:1px solid {edge}; border-radius:7px; padding:8px; }}
        QLabel#preview {{ color:{muted}; padding:0; }}
        QPushButton {{ padding:8px 17px; font-weight:600; }}
        QPushButton:hover,QTabBar::tab:hover {{border-color:#12968b;color:#12968b;}}
        QPushButton#go,QTabBar::tab:selected {{background:#087e76;color:white;border-color:#087e76;}}
        QPushButton#go:hover {{background:#066961;}}
        QPushButton:disabled,QPushButton#go:disabled {{background:{edge};color:{muted};border-color:{edge};}}
        QTabBar::tab {{padding:10px 20px;background:{paper};border:1px solid {edge};border-radius:7px;margin:2px;}}
        QHeaderView::section {{background:{paper};color:{muted};padding:8px;border:0;border-bottom:1px solid {edge};}}
        QTableWidget {{selection-background-color:{selected};selection-color:{fg};outline:none;}}
        QTableWidget::item {{border:0;padding:4px;}}
        QProgressBar {{border:none;background:{edge};border-radius:3px;}}
        QProgressBar::chunk {{background:#12968b;border-radius:3px;}}
        QComboBox::drop-down {{border:none;width:24px;}}
        QSpinBox::up-button,QSpinBox::down-button {{border:none;width:20px;}}
        QComboBox QAbstractItemView {{background:{paper};selection-background-color:#087e76;selection-color:white;}}
        """)
    def page(self):
        w=QWidget()
        self.pages.append(w)
        self.stack.addWidget(w)
        layout=QVBoxLayout(w)
        layout.setContentsMargins(0,2,0,0)
        layout.setSpacing(12)
        return layout

    def output(self,layout,title,fn):
        i=len(self.dirs)
        e=QLineEdit(self.settings.value('dir'+str(i),''))
        e.setReadOnly(True)
        e.setPlaceholderText('选择保存位置')
        self.dirs.append(e)
        def browse():
            p=QFileDialog.getExistingDirectory(self,'选择输出目录',e.text() or str(m.ROOT.parent))
            if p:
                e.setText(p)
                self.settings.setValue('dir'+str(i),p)
                self.refresh()
        b=button(title,fn,True)
        self.actions.append(b)
        layout.addLayout(row('输出目录',e,button('浏览…',browse),b))

    def video_page(self):
        l=self.page()
        self.small=canvas('视频预览',100)
        self.small.setFixedSize(180,102)
        self.title=QLabel()
        self.title.setTextFormat(Qt.PlainText)
        self.title.setWordWrap(True)
        self.title.setMinimumWidth(300)
        self.lang=box()
        self.lang.setMinimumWidth(160)
        self.lang.currentIndexChanged.connect(self.rows)
        l.addLayout(row(self.small,self.title,1,'音轨',self.lang))
        self.table=QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels(['画质','分辨率','帧率','视频编码','输出格式','预计大小'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemSelectionChanged.connect(self.refresh)
        l.addWidget(self.table,1)
        self.filename=QLabel()
        self.filename.setTextFormat(Qt.PlainText)
        self.filename.setWordWrap(True)
        l.addWidget(self.filename)
        self.output(l,'开始下载',self.download)

    def cover_page(self):
        l=self.page()
        self.big=canvas('解析链接后在这里预览封面',208)
        self.big.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        l.addWidget(self.big,1)
        self.sizes=box()
        self.sizes.setMinimumWidth(250)
        self.sizes.activated.connect(self.get_cover)
        self.imageformat=box(['原图','JPG','PNG'])
        self.imageformat.setCurrentIndex(self.settings.value('image',0,type=int))
        self.imageformat.currentIndexChanged.connect(lambda i:self.settings.setValue('image',i))
        self.details=QLabel()
        l.addLayout(row('封面版本',self.sizes,self.details,1,'文件格式',self.imageformat))
        self.output(l,'保存封面',self.save)

    def merge_page(self):
        l=self.page()
        self.paths={}
        self.notes={}
        self.thumb=canvas('画面预览',90)
        self.thumb.setFixedSize(160,90)
        for k,label in [('v','视频文件'),('a','音频文件')]:
            e=QLineEdit()
            e.setReadOnly(True)
            e.setPlaceholderText('选择本地视频' if k=='v' else '选择音频或含音轨的视频')
            self.paths[k]=e
            l.addLayout(row(label,e,button('选择…',lambda k=k:self.pick(k))))
            self.notes[k]=QLabel('等待选择')
            if k=='v': l.addLayout(row(self.thumb,self.notes[k],1))
            else:
                self.tracks=box()
                self.tracks.setMinimumWidth(145)
                self.tracks.currentIndexChanged.connect(self.plan)
                l.addLayout(row(self.notes[k],1,self.tracks))
        self.mode=box(['自动 · 优先保留原编码','兼容 MP4 · H.264 + AAC','MKV · 直接封装'])
        self.keep=QCheckBox('保留视频原声为附加音轨')
        self.offset=QSpinBox()
        self.offset.setRange(-86400000,86400000)
        self.offset.setSuffix(' ms')
        self.offset.setSingleStep(100)
        self.offset.setToolTip('正值延后声音，负值提前声音')
        self.short=QCheckBox('按较短轨道结束')
        l.addLayout(row('输出格式',self.mode,1,self.keep))
        l.addLayout(row('音频偏移',self.offset,'正值延后，负值提前',1,self.short))
        self.summary=QLabel()
        self.summary.setWordWrap(True)
        l.addWidget(self.summary)
        l.addStretch()
        self.name=QLineEdit()
        self.name.setPlaceholderText('不含扩展名')
        self.ext=QLabel()
        l.addLayout(row('文件名称',self.name,self.ext))
        for signal in [self.mode.currentIndexChanged,self.keep.toggled,self.short.toggled,self.offset.valueChanged,self.name.textChanged]:
            signal.connect(self.plan)
        self.output(l,'开始合并',self.combine)

    def switch(self,i):
        self.addr.setVisible(i!=2)
        self.stack.setCurrentIndex(i)
        QTimer.singleShot(0,self.redraw)

    def reset(self):
        self.data=self.pic=None
        self.videos=self.audios=self.images=[]
        self.table.setRowCount(0)
        self.title.setText('粘贴地址并解析，随后点选画质')
        self.small.setText('视频预览')
        self.big.setText('解析链接后在这里预览封面')
        self.details.clear()
        self.sizes.clear()
        self.lang.clear()
        self.refresh()

    def refresh(self):
        busy=bool(self.task)
        self.addr.setEnabled(not busy)
        for p in self.pages: p.setEnabled(not busy)
        self.cancel.setEnabled(busy)
        self.open.setVisible(bool(self.out))
        self.folder.setVisible(bool(self.out))
        i=self.table.currentRow()
        video=bool(self.data and 0<=i<len(self.videos) and self.table.selectedItems())
        self.filename.setText('选择一行画质后开始下载')
        if video:
            self.filename.setText('文件名   '+self.video_name())
        for k,ok in enumerate([video,bool(self.pic),len(self.local)==2 and bool(self.name.text().strip())]):
            self.actions[k].setEnabled(bool(ok and self.dirs[k].text()))

    def update_progress(self,msg,value):
        self.status.setText(msg.replace('Unknown','估算中'))
        self.bar.setRange(0,0 if value<0 else 100)
        self.bar.setValue(max(value,0))

    def run(self,label,fn,callback=None):
        if self.task: return
        self.out=None
        self.task=m.Job(self.progress.emit,self.cookie_file)
        self.callback=callback
        self.update_progress(label,-1)
        self.refresh()
        def work():
            try:
                result=fn(self.task)
                self.done.emit(result,None)
            except Exception as e: self.done.emit(None,e)
        threading.Thread(target=work,daemon=True).start()

    def abort(self):
        if self.task:
            self.task.stop.set()
            self.status.setText('正在取消…')
            self.cancel.setEnabled(False)

    def finish(self,result,error):
        self.task=None
        self.refresh()
        if self.closing:
            self.close()
            return
        if isinstance(error,m.Canceled):
            self.update_progress('任务已取消',0)
            return
        try:
            if error: raise error
            if self.callback:
                self.update_progress('已就绪',0)
                self.callback(result)
            else:
                self.out=result
                self.update_progress('已保存  '+result.name,100)
        except Exception as e: self.error(e)
        self.refresh()

    def login_options(self,required=False):
        dialog=QDialog(self)
        dialog.setWindowTitle('YouTube 登录帮助')
        dialog.setMinimumWidth(605)
        layout=QVBoxLayout(dialog)
        layout.setContentsMargins(24,20,24,20)
        layout.setSpacing(12)
        title=QLabel('YouTube 要求验证' if required else '如何使用登录文件')
        title.setObjectName('title')
        layout.addLayout(row(title,1,'已选择文件 · 尚未验证' if self.cookie_file else '当前为匿名访问'))
        info=QLabel('只在需要时使用自己的登录文件。文件可用于访问账号，请勿分享或上传。')
        info.setWordWrap(True)
        layout.addWidget(info)
        tabs=QTabBar()
        tabs.addTab('① 新设备 · 安装扩展')
        tabs.addTab('② 使用扩展 · 导出登录文件')
        layout.addWidget(tabs)
        pages=QStackedWidget()
        layout.addWidget(pages)
        tabs.currentChanged.connect(pages.setCurrentIndex)
        def page():
            w=QWidget()
            pages.addWidget(w)
            content=QVBoxLayout(w)
            content.setContentsMargins(0,4,0,4)
            content.setSpacing(10)
            return content
        content=page()
        def step(n,title,body):
            label=QLabel(f'<b>{n}　{title}</b>')
            content.addWidget(label)
            detail=QLabel(body)
            detail.setWordWrap(True)
            detail.setContentsMargins(28,0,0,0)
            content.addWidget(detail)
        def helper(text,fn):
            btn=button(text,fn)
            btn.setAutoDefault(False)
            return btn
        def copy_button(label,value):
            def copy_value():
                QApplication.clipboard().setText(value)
                btn.setText('已复制 ✓')
                QTimer.singleShot(1800,btn,lambda:btn.setText(label))
            btn=helper(label,copy_value)
            return btn
        store_url='https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc'
        def open_store():
            try: os.startfile(store_url)
            except OSError: QMessageBox.warning(dialog,'无法打开商店','请复制商店地址，在 Chrome 或 Edge 普通窗口中打开。')
        step(1,'在普通窗口安装 Get cookies.txt LOCALLY',
             '确认完整名称包含 LOCALLY，检查权限后点「添加至 Chrome」→「添加扩展程序」。Edge 如有提示，先允许来自其他商店的扩展。')
        content.addLayout(row(helper('打开 Chrome 应用商店',open_store),copy_button('复制商店地址',store_url),1))
        step(2,'允许扩展在无痕窗口运行',
             '复制对应浏览器的管理地址，粘贴到普通窗口地址栏并回车。找到扩展 →「详情」→ 开启「在无痕模式下启用」或「允许在 InPrivate 中运行」。')
        content.addLayout(row(copy_button('复制 Chrome 管理地址','chrome://extensions/'),
                              copy_button('复制 Edge 管理地址','edge://extensions/'),1))
        step(3,'确认扩展可用',
             '按 Ctrl + Shift + N 打开无痕窗口，点工具栏的拼图图标，确认能找到该扩展。若列表里没有，请检查上一步的开关并重新打开无痕窗口。')
        content.addStretch()
        content.addLayout(row(1,helper('下一步  →  导出登录文件',lambda:tabs.setCurrentIndex(1))))
        content=page()
        step(1,'在无痕窗口登录 YouTube',
             'Chrome 或 Edge 按 Ctrl + Shift + N。只保留一个无痕标签页，在其中登录自己的账号。')
        step(2,'复制地址，回到刚才的同一个标签页',
             '按 Ctrl + L 选中地址栏，再按 Ctrl + V 和回车。看到一页纯文字就可以了，无需下载该页面。')
        url='https://www.youtube.com/robots.txt'
        address=QLineEdit(url)
        address.setReadOnly(True)
        def copy_url():
            QApplication.clipboard().setText(url)
            copy.setText('已复制 ✓')
        copy=button('复制地址',copy_url,True)
        content.addLayout(row(address,copy))
        why=QLabel('为什么要换页？停留在视频页时，YouTube 可能更新登录信息。切到这个静态页面有助于减少导出后失效的情况。')
        why.setWordWrap(True)
        content.addWidget(why)
        step(3,'点拼图图标 → Get cookies.txt LOCALLY',
             '在刚才的纯文字页面打开扩展，确认当前站点为 youtube.com，格式选 Netscape。点 Export（导出当前站点），不要选 Export All（全部站点）或 JSON。')
        step(4,'找到下载的 .txt 文件，再回到这里',
             '按 Ctrl + J 查看下载记录。保存后关闭无痕窗口，点下方「选择登录文件」，选中该文件后重新解析。使用账号存在风险，登录不保证成功。')
        content.addStretch()
        if self.cookie_file: tabs.setCurrentIndex(1)
        choice=None
        def choose(action):
            nonlocal choice
            choice=action
            dialog.accept()
        def action(label,key,primary=False):
            btn=button(label,lambda:choose(key),primary)
            btn.setAutoDefault(False)
            return btn
        copy.setAutoDefault(False)
        browse,cover,clear,select='browse','cover','clear','select'
        actions=[]
        if self.link.text().strip():
            actions.append(action('查看原视频',browse))
            if required: actions.append(action('只取封面',cover))
        if self.cookie_file: actions.append(action('停用登录',clear))
        actions.extend([1,action('关闭',None),action('更换文件' if self.cookie_file else '选择登录文件',select,True)])
        layout.addLayout(row(*actions))
        dialog.exec()
        if not choice: return
        if choice==browse:
            try: os.startfile(m.canonical(self.link.text().strip()))
            except Exception as e: self.error(e)
            return
        if choice==cover:
            self.tabs.setCurrentIndex(1)
            self.fetch_public_cover()
            return
        if choice==clear:
            self.cookie_file=None
        elif choice==select:
            path,_=QFileDialog.getOpenFileName(self,'选择自己的 YouTube 登录文件','','Netscape Cookies (*.txt);;所有文件 (*)')
            if not path: return
            self.cookie_file=path
        self.auth.setText('登录文件已启用' if self.cookie_file else '登录选项')
        self.reset()
        self.update_progress('登录文件已启用，请重新解析' if self.cookie_file else '已切换到匿名访问',0)

    def fetch_public_cover(self):
        url=self.link.text().strip()
        self.reset()
        self.run('正在获取公开封面…',lambda j:m.public_cover(j,url),self.parsed)

    def error(self,e):
        if isinstance(e,m.LoginRequired):
            if self.tabs.currentIndex()==1 and not self.data:
                self.fetch_public_cover()
                return
            self.update_progress('YouTube 要求登录验证，请检查登录选项',0)
            self.login_options(True)
            return
        self.update_progress('未完成，请检查后重试',0)
        msg=str(e)
        if '403' in msg: msg='媒体链接失效或访问受限，请重新解析。\n'+msg
        if 'No space' in msg: msg='磁盘空间不足。\n'+msg
        if 'Permission' in msg: msg='无法写入，请更换输出目录。\n'+msg
        QMessageBox.warning(self,'未完成',msg)

    def closeEvent(self,event):
        if self.task:
            event.ignore()
            if QMessageBox.question(self,'退出','取消正在进行的任务并退出？')==QMessageBox.Yes:
                self.closing=True
                if self.task: self.abort()
                else: QTimer.singleShot(0,self.close)

    def parse(self):
        url=self.link.text().strip()
        self.reset()
        self.run('正在解析视频和音轨…',lambda j:m.parse(j,url),self.parsed)

    def parsed(self,data):
        self.data=data
        self.title.setText(data['title']+'\n\n'+m.duration(data.get('duration')))
        if data.get('cover_only'): self.title.setText(data['title']+'\n仅获取了封面。请重新解析以获取画质。')
        self.videos,self.audios=m.formats(data)
        self.images=m.covers(data)
        for a in self.audios:
            lang=a.get('language','und')
            tag={'ja':'日语','en':'英语','en-US':'英语','zh':'中文'}.get(lang,lang or '默认')
            self.lang.addItem(tag+(' · 原声' if 'original' in str(a.get('format_note')).lower() else ''))
        self.rows()
        for f in self.images:
            file=f['url'].split('?')[0].split('/')[-1]
            key,ext=file.rsplit('.',1)
            label={'maxresdefault':'最高画质','hq720':'高清 720p','sddefault':'标准画质','hqdefault':'高画质','mqdefault':'中等画质','default':'小图','0':'默认封面'}.get(key,'预览帧 '+key)
            self.sizes.addItem(f'{label}  ·  {ext.upper()}')
        if self.images: self.get_cover(0)
        else: self.big.setText('没有可用封面')

    def audio(self,v):
        if self.audios: return self.audios[self.lang.currentIndex()]
        return None

    def rows(self):
        if not self.data: return
        self.table.setRowCount(len(self.videos))
        for i,v in enumerate(self.videos):
            a=self.audio(v)
            codec=v['vcodec'].split('.')[0]
            ac=(a or v).get('acodec') or 'none'
            ext=m.container(0,codec,[ac])
            sizes=[f.get('filesize') or f.get('filesize_approx') for f in (v,a) if f]
            values=[str(v['height'])+'p',f"{v['width']} × {v['height']}",str(v.get('fps') or '—'),
                    {'avc1':'H.264','vp09':'VP9','av01':'AV1'}.get(codec,codec),ext.upper(),
                    m.size(sum(sizes)) if all(sizes) else '未知']
            for k,value in enumerate(values):
                item=QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignCenter)
                if ac=='none': item.setFlags(Qt.NoItemFlags)
                self.table.setItem(i,k,item)
        self.refresh()

    def video_name(self):
        i=self.table.currentRow()
        v=self.videos[i]
        return m.safe(self.data['title'][:88]+f" - {v['height']}p")+'.'+self.table.item(i,4).text().lower()

    def download(self):
        v=self.videos[self.table.currentRow()]
        a=self.audio(v)
        path=self.destination(0,*self.video_name().rsplit('.',1))
        if path: self.run('准备下载…',lambda j:m.download(j,self.data,v,a,path))

    def destination(self,i,name,ext):
        try: return m.target(self.dirs[i].text(),name,ext)
        except Exception as e: self.error(e)

    def get_cover(self,index):
        self.pic=None
        self.big.setText('加载封面…')
        self.details.clear()
        self.run('正在读取封面…',lambda j:m.picture(j,self.images,index),self.loaded)

    def loaded(self,pic):
        self.pic=pic
        self.sizes.setCurrentIndex(pic[0])
        label=self.sizes.currentText().split('  ·  ')[0]
        self.sizes.setItemText(pic[0],f'{label}  ·  {pic[2].upper()}  {pic[3][0]} × {pic[3][1]}')
        self.details.setText(f'实际尺寸  {pic[3][0]} × {pic[3][1]}  ·  {pic[2].upper()}')
        self.redraw()

    def redraw(self):
        if self.pic:
            for w in (self.small,self.big): show_image(w,self.pic[1])

    def resizeEvent(self,event):
        if hasattr(self,'pic'): self.redraw()

    def save(self):
        ext=[self.pic[2],'jpg','png'][self.imageformat.currentIndex()]
        path=self.destination(1,self.data['title'][:90]+' - 封面',ext)
        if path: self.run('保存封面…',lambda j:m.save_cover(j,self.pic,path))

    def pick(self,k):
        path,_=QFileDialog.getOpenFileName(self,'选择文件',self.paths[k].text() or str(m.ROOT.parent),
            '媒体文件 (*.mp4 *.mkv *.mov *.avi *.webm *.flv *.ts *.m4v *.m4a *.mp3 *.ogg *.opus *.wav *.flac *.aac *.m4s);;所有文件 (*)')
        if path: self.load_file(k,path)

    def load_file(self,k,path):
        def inspect(j):
            vs,aus=m.probe(j,path,k)
            raw=None
            if k=='v':
                try: raw=m.preview(j,path)
                except RuntimeError: pass
            return vs,aus,raw
        def apply(result):
            vs,aus,raw=result
            self.paths[k].setText(path)
            self.local[k]=vs,aus
            if k=='v':
                v=vs[0]
                fps=v.get('avg_frame_rate','0/0')
                rate=round(float(Fraction(fps)),2) if fps!='0/0' else '—'
                self.notes[k].setText(f"{v['codec_name'].upper()}   ·   {v['width']} × {v['height']}   ·   {rate} fps\n\n{m.duration(v['seconds'])}   ·   内置音轨 {len(aus)} 条")
                self.thumb.setText('预览不可用')
                if raw: show_image(self.thumb,raw)
                self.name.setText(Path(path).stem[:88]+' - 合并')
            else:
                self.tracks.clear()
                for i,a in enumerate(aus):
                    tags=a.get('tags',{})
                    self.tracks.addItem(f"音轨 {i+1}  ·  {tags.get('language','')} {tags.get('title','')}"[:36])
            self.plan()
        self.run('正在识别媒体文件…',inspect,apply)

    def plan(self):
        self.keep.setEnabled('v' in self.local and bool(self.local['v'][1]))
        if 'a' in self.local and self.tracks.currentIndex()>=0:
            a=self.local['a'][1][self.tracks.currentIndex()]
            self.notes['a'].setText(f"{a['codec_name'].upper()}   ·   {a.get('sample_rate','—')} Hz   ·   {a.get('channels','—')} 声道   ·   {m.duration(a['seconds'])}")
        else: a=None
        self.ext.setText('自动')
        self.summary.setText('选择两个本地文件后，自动识别编码和时长。')
        if a and 'v' in self.local:
            vs,old=self.local['v']
            v=vs[0]
            codecs=[s['codec_name'] for s in [a]+(old if self.keep.isChecked() else [])]
            mode=self.mode.currentIndex()
            self.ext.setText('.'+m.container(mode,v['codec_name'],codecs))
            changes=[]
            if mode==1:
                if v['codec_name']!='h264': changes.append('画面转 H.264')
                if any(c!='aac' for c in codecs): changes.append('非 AAC 音轨转 AAC')
            desc='、'.join(changes)+'（耗时较长，可能损失质量）' if changes else '直接封装，无需转码'
            if old: desc+='  ·  '+('保留原声' if self.keep.isChecked() else '替换原声')
            note='时长差未知'
            if v['seconds'] and a['seconds']:
                delta=v['seconds']-a['seconds']-self.offset.value()/1000
                note=f'偏移后时长差 {abs(delta):.3f} 秒'
                if abs(delta)>1:
                    note+='  ·  '+(('截短画面' if delta>0 else '截短外部音频') if self.short.isChecked() else ('画面末尾无外部音频' if delta>0 else '声音将延续至画面结束后'))
            self.summary.setText(desc+'\n'+note)
        self.refresh()

    def combine(self):
        path=self.destination(2,self.name.text(),self.ext.text()[1:])
        args=(self.paths['v'].text(),self.paths['a'].text(),path,self.mode.currentIndex(),
              self.tracks.currentIndex(),self.keep.isChecked(),self.offset.value(),self.short.isChecked())
        if path: self.run('准备合并…',lambda j:m.merge(j,*args))

if __name__=='__main__':
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    w=Window()
    w.show()
    sys.exit(app.exec())
