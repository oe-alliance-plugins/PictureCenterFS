#####################################
#      PictureCenterFS for VU+      #
#                                   #
#          Enigma2 Plugin           #
#                                   #
#  Coded by shadowrider (c)2011     #
#  Py3-Version: Mr.Servo @openA.TV  #
#####################################

# PYTHON IMPORTS
from configparser import ConfigParser
from functools import lru_cache
from os import listdir, makedirs, remove, replace, scandir
from os.path import basename, dirname, exists, getsize, isdir, isfile, join, realpath, splitext
from random import randint, shuffle
from re import findall
from time import localtime, mktime, monotonic, strftime, strptime
from PIL import Image, ImageDraw, ImageOps
from PIL.ExifTags import TAGS

# ENIGMA IMPORTS
from enigma import ePicLoad, ePoint, eServiceReference, eSize, eTimer, gFont, getDesktop, iPlayableService

from skin import parseColor
from Components.ActionMap import ActionMap, HelpableActionMap
from Components.config import ConfigDirectory, ConfigEnableDisable, ConfigInteger, ConfigNothing, ConfigSelection, ConfigSequence, ConfigText, NoSave, config, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.ServiceEventTracker import ServiceEventTracker
from Components.ServicePosition import ServicePositionGauge
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Screens.ChoiceBox import ChoiceBox
from Screens.HelpMenu import HelpableScreen
from Screens.InfoBarGenerics import InfoBarSeek
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.Directories import SCOPE_CURRENT_SKIN, resolveFilename
from Tools.LoadPixmap import LoadPixmap

# PLUGIN IMPORTS
from . import DATAFILE, DATAPATH, _, __version__  # for localized messages
from .files import MARKFILE, SKINPATH, TYPE_MOV, BackupLocationBox, PictureCenterFS7_Filemenu, backup, load_skin, save_mark, skin_folder
from .mounts import AutoMount

MODULE_NAME = __name__.split(".")[-2]
TYPE_PIC = (".jpg", ".jpeg", ".jpe", ".bmp", ".png")
MOVIE_PIC = f"{SKINPATH}pictures/mov.jpg"
BACKGROUND = "/tmp/bgr.png"
SAVER_SEARCH = 10  # seconds

Farbe = [
	("transparent", _("transparent")), ("skin0", _("from Plugin-Skin")), ("skin", _("from System-Skin")), ("black", _("black")), ("white", _("white")),
	("gray", _("gray")), ("silver", _("silver")), ("slategray", _("slategray")),
	("aquamarine", _("aquamarine")),
	("yellow", _("yellow")), ("greenyellow", _("greenyellow")), ("gold", _("gold")),
	("red", _("red")), ("tomato", _("tomato")), ("darkred", _("darkred")), ("indianred", _("indianred")), ("orange", _("orange")), ("darkorange", _("darkorange")), ("orangered", _("orangered")),
	("green", _("green")), ("lawngreen", _("lawngreen")), ("darkgreen", _("darkgreen")), ("lime", _("lime")), ("lightgreen", _("lightgreen")),
	("blue", _("blue")), ("blueviolet", _("blueviolet")), ("indigo", _("indigo")), ("darkblue", _("darkblue")), ("cadetblue", _("cadetblue")), ("cornflowerblue", _("cornflowerblue")), ("lightblue", _("lightblue")),
	("magenta", _("magenta")), ("violet", _("violet")), ("darkorchid", _("darkorchid")), ("deeppink", _("deeppink")), ("cyan", _("cyan")),
	("brown", _("brown")), ("sandybrown", _("sandybrown")), ("moccasin", _("moccasin")), ("rosybrown", _("rosybrown")), ("olive", _("olive"))
]
TEXT_COLORS = [("#00000000", _("black")), ("#009eb9ff", _("blue")), ("#00ff5a51", _("red")), ("#00ffe875", _("yellow")), ("#0038FF48", _("green"))]
SORT_FILES = [("name", _("Name")), ("revers", _("Name reverse")), ("date", _("record date ascending")), ("date_reverse", _("record date descending"))]
SORT_PICTURES = [("all", _("None"))] + SORT_FILES + [("random", _("Random"))]
AT_THE_END = [("restart", _("Endless")), ("stop", _("Stop")), ("exit", _("Back to Startscreen"))]
framesize = NoSave(ConfigInteger(default=0, limits=(0, 9999)))
thumbsize = NoSave(ConfigInteger(default=max(200, getDesktop(0).size().width() * 200 // 1280), limits=(100, 999)))
thumbdelaying = NoSave(ConfigInteger(default=500, limits=(100, 9999)))
distance_infoline2 = NoSave(ConfigSequence(seperator=",", default=[130, 130], limits=[(0, 9999), (0, 9999)]))
slidetime = NoSave(ConfigInteger(default=5, limits=(1, 999)))
slideeffekt = NoSave(ConfigSelection(default=0, choices=[(0, _("Off")), (1, _("Maximum quality")), (2, _("fast")), (3, _("faster"))]))
maxtime = NoSave(ConfigInteger(default=30, limits=(1, 60)))
zoomsize = NoSave(ConfigInteger(default=200, limits=(100, getDesktop(0).size().height() - 100)))
sprungzahl = NoSave(ConfigInteger(default=5, limits=(1, 30)))
resize = NoSave(ConfigSelection(default="1", choices=[("0", _("simple")), ("1", _("better"))]))
thumbquali = NoSave(ConfigSelection(default=0, choices=[(0, _("speed")), (1, _("quality"))]))
thumbtxtsize = NoSave(ConfigInteger(default=min(35, max(14, getDesktop(0).size().width() * 14 // 1280)), limits=(14, 35)))
thumbtxtcol = NoSave(ConfigSelection(default="#0038FF48", choices=list(TEXT_COLORS)))
thumbbackcol = NoSave(ConfigSelection(default="#00000000", choices=list(TEXT_COLORS)))
info_size = NoSave(ConfigSelection(default=0, choices=[(0, _("normal")), (1, _("big")), (2, _("from skin"))]))
cache = NoSave(ConfigEnableDisable(default=True))
infoline = NoSave(ConfigEnableDisable(default=False))
excludeconf = NoSave(ConfigText(default="mp4,mpg", fixed_size=False))
ch_tast = NoSave(ConfigSelection(default="up", choices=[("down", _("Next Page")), ("up", _("Previous page"))]))
std_read_sub = NoSave(ConfigEnableDisable(default=True))
saver_on = NoSave(ConfigEnableDisable(default=True))
saver_path = NoSave(ConfigDirectory(default="/media/hdd/"))
saver_subdirs = NoSave(ConfigEnableDisable(default=True))
list_func = NoSave(ConfigEnableDisable(default=False))
loop2 = NoSave(ConfigSelection(default="restart", choices=list(AT_THE_END)))
loop3 = NoSave(ConfigSelection(default="restart", choices=list(AT_THE_END)))
symbols = NoSave(ConfigEnableDisable(default=True))
symbols_ah = NoSave(ConfigInteger(default=0, limits=(0, 600)))
show_name = NoSave(ConfigEnableDisable(default=True))
a_rotate = NoSave(ConfigEnableDisable(default=False))
bgcolor = NoSave(ConfigSelection(choices=list(Farbe), default="skin0"))
z1_bgcolor = NoSave(ConfigSelection(choices=list(Farbe), default="transparent"))
textcolor = NoSave(ConfigSelection(default="#0038FF48", choices=TEXT_COLORS + [("skin", _("from skin"))]))
default_dir = NoSave(ConfigDirectory(default="/tmp"))
default_ok = NoSave(ConfigSelection(default="Folder- and Filelist", choices=[("Folder- and Filelist", _("Folder- and Filelist")), ("Show Pictures", _("Show Pictures")), ("Diashow", _("Diashow"))]))
playvideo = NoSave(ConfigEnableDisable(default=False))
fromskin = NoSave(ConfigSelection(default=1, choices=[(2, _("from settings")), (1, _("from skin"))]))
osd_alpha_off = NoSave(ConfigEnableDisable(default=True))
filesort = NoSave(ConfigSelection(default="name", choices=list(SORT_FILES)))
fullbildsort = NoSave(ConfigSelection(default="all", choices=list(SORT_PICTURES)))
saver_random = NoSave(ConfigSelection(default="all", choices=list(SORT_PICTURES)))
SETTINGS = {
	"slidetime": slidetime, "symbols_ah": symbols_ah, "list_func": list_func, "slideeffekt": slideeffekt, "maxtime": maxtime, "resize": resize,
	"thumbquali": thumbquali, "thumbdelaying": thumbdelaying, "thumbsize": thumbsize, "cache": cache, "infoline": infoline, "fullbildsort": fullbildsort,
	"filesort": filesort, "excludeconf": excludeconf, "framesize": framesize, "fromskin": fromskin, "distance_infoline2": distance_infoline2,
	"loop2": loop2, "loop3": loop3, "bgcolor": bgcolor, "z1_bgcolor": z1_bgcolor, "textcolor": textcolor, "default_dir": default_dir,
	"std_read_sub": std_read_sub, "default_ok": default_ok, "a_rotate": a_rotate, "zoomsize": zoomsize, "ch_tast": ch_tast, "sprungzahl": sprungzahl,
	"symbols": symbols, "thumbtxtsize": thumbtxtsize, "info_size": info_size, "thumbtxtcol": thumbtxtcol, "thumbbackcol": thumbbackcol,
	"show_name": show_name, "playvideo": playvideo, "osd_alpha_off": osd_alpha_off, "saver_on": saver_on, "saver_path": saver_path,
	"saver_random": saver_random, "saver_subdirs": saver_subdirs
}
DEFAULTS = {name: element.value for name, element in SETTINGS.items()}
vollbildsets = []  # sort order of the pictures, info line, ignore movies, read subdirectories, sort order of the list
exclude = ()
pics2 = {}


def read_data():
	parser = ConfigParser(interpolation=None)  # a path may contain %
	parser.read(DATAFILE, encoding="utf-8")
	return parser


def write_data(parser):
	makedirs(DATAPATH, exist_ok=True)
	with open(DATAFILE, "w", encoding="utf-8") as file:
		parser.write(file)


def convert_setting(element, default, value):
	if isinstance(element, ConfigSelection):
		for choice in element.choices:
			if str(choice).lower() == value.lower():
				return choice
		raise ValueError(value)
	if isinstance(element, ConfigEnableDisable):
		return value == "True"
	if isinstance(default, list):
		numbers = [int(x) for x in findall(r"\d+", value)]
		if len(numbers) != len(default):
			raise ValueError(value)
		return numbers
	return int(value) if isinstance(default, int) else value


def set_exclude():
	global exclude
	exclude = tuple(x.strip().lower() for x in excludeconf.value.split(",") if x.strip())


def load_settings():
	global vollbildsets
	parser = read_data()
	for name, element in SETTINGS.items():
		value = DEFAULTS[name]
		if parser.has_option("settings", name):
			try:
				value = convert_setting(element, value, parser.get("settings", name).strip())
			except ValueError as err:
				print(f"[{MODULE_NAME}] setting {name} ignored: {err}")
		element.value = list(value) if isinstance(value, list) else value
	vollbildsets = [fullbildsort.value, infoline.value, playvideo.value, std_read_sub.value, filesort.value]
	set_exclude()


def save_settings():
	parser = read_data()
	parser.remove_section("settings")
	parser.add_section("settings")
	for name, element in SETTINGS.items():
		parser.set("settings", name, str(element.value))
	write_data(parser)


def find_pictures():  # again for every start: the skin and its resolution can change without a restart
	folder = skin_folder()
	for name in ("txt_pin", "pic", "up", "pin", "ordner", "err_pin"):
		pics2[name] = f"{SKINPATH}{folder}/pictures/{name}.png"
	for name in ("pcfs_play", "pcfs_random", "pcfs_pause", "b_pcfs_play", "b_pcfs_random", "b_pcfs_pause"):
		pics2[name] = f"{SKINPATH}pictures/{name}.png"
	for skin_dir in ("Extensions/PictureCenterFS/pictures/", "extensions/"):
		if exists(resolveFilename(SCOPE_CURRENT_SKIN, skin_dir)):
			for name in pics2:
				path = resolveFilename(SCOPE_CURRENT_SKIN, f"{skin_dir}{name}.png")
				if exists(path):
					pics2[name] = path
			break


def show_background(widget, width, height, color):
	im = Image.new("P", (width, height), 0)
	ImageDraw.Draw(im).rectangle((0, 0, width, height), color)
	im.save(BACKGROUND, "PNG")
	widget.instance.setPixmapFromFile(BACKGROUND)
	widget.instance.setTransparent(0)


def read_exif(path):
	try:
		with Image.open(path) as img:
			exif = img.getexif()
			return {TAGS[k]: v for k, v in [*exif.items(), *exif.get_ifd(0x8769).items()] if k in TAGS}
	except Exception as err:  # PIL raises all kinds of errors for broken files
		print(f"[{MODULE_NAME}] no Exif data in {path}: {err}")
	return {}


def show_exif(session, path, info):
	if info:
		session.open(Show_Exif, info, path)
	else:
		session.open(MessageBox, _("No Exif data available"), MessageBox.TYPE_INFO, timeout=5, close_on_any_key=True)


@lru_cache(maxsize=5000)
def record_date(path, mtime):  # the picture is only opened again if it was changed
	try:
		return mktime(strptime(str(read_exif(path).get("DateTimeOriginal"))[:19], "%Y:%m:%d %H:%M:%S"))
	except (OverflowError, ValueError):
		return mtime


def list_files(path, browse=False, seconds=None):  # browse: the list of one directory, else the pictures for the full screen
	sort = vollbildsets[4]
	types = TYPE_PIC if vollbildsets[2] else TYPE_PIC + TYPE_MOV
	subdirs = vollbildsets[3] is True and not browse
	dirs, files, seen = [], [], set()
	todo = [path]
	end = monotonic() + seconds if seconds else None
	while todo and not (end and monotonic() > end):
		directory = todo.pop()
		real = realpath(directory)
		if real in seen:  # links can point to a parent directory
			continue
		seen.add(real)
		try:
			with scandir(directory) as entries:
				for entry in entries:
					if end and monotonic() > end:
						print(f"[{MODULE_NAME}] search in {path} stopped after {seconds} seconds, {len(files)} pictures")
						break
					name = entry.name
					if name.startswith((".", "@")) or any(x in name.lower() for x in exclude):
						continue
					if entry.is_dir():
						if subdirs:
							todo.append(entry.path)
						elif browse:
							dirs.append((f"{entry.path}/", name, sort, True, "dir", True, 1, 0))
					elif name.lower().endswith(types) and entry.path != BACKGROUND:
						try:
							stat = entry.stat()
						except OSError:  # a broken link must not hide the other pictures
							continue
						if stat.st_size:
							date, text = 0, ""
							if "date" in sort:
								date = stat.st_mtime if name.lower().endswith(TYPE_MOV) else record_date(entry.path, stat.st_mtime)
								text = strftime("%d.%m.%Y", localtime(date))
							files.append((entry.path, name, sort, True, "file", 1, date, text))
		except OSError as err:
			print(f"[{MODULE_NAME}] {err}")
	if "date" in sort:
		files.sort(key=lambda x: x[6])
	elif sort != "all":
		files.sort(key=lambda x: x[1].lower())
	if "revers" in sort:
		files.reverse()
	dirs.sort(key=lambda x: x[1].lower())
	return dirs, files


def is_marks(path):
	return path == MARKFILE or path.endswith("_pcfs.txt")


def read_marks(path, add_file=None, del_file=None):
	files = []
	if isfile(path):
		with open(path, encoding="utf-8", errors="surrogateescape") as file:
			files = [x.strip() for x in file if x.strip()]
	marks = [x for x in files if x != del_file]
	if add_file and add_file not in marks:
		marks.append(add_file)
	if marks != files:
		with open(path, "w", encoding="utf-8", errors="surrogateescape") as file:
			file.writelines(f"{x}\n" for x in marks)
	return [(x, basename(x), "all", True, "file", 1, 0, "") for x in marks]


def list_pictures(path):
	return read_marks(path) if is_marks(path) else list_files(path)[1]


def list_saver(path):  # the default is the whole hard disk, the search blocks the receiver
	global vollbildsets
	saved = vollbildsets
	vollbildsets = [saver_random.value, False, True, saver_subdirs.value, "name" if saver_random.value in ("all", "random") else saver_random.value]
	try:
		return list_files(path, seconds=SAVER_SEARCH)[1]
	finally:
		vollbildsets = saved


load_settings()


class OsdAlpha:
	PATH = "/proc/stb/video/alpha"

	def __init__(self, screen):
		self.original = None
		self.disableTransparency()
		screen.onClose.append(self.restore)

	def disableTransparency(self):
		if not osd_alpha_off.value or self.original is not None:
			return
		try:
			with open(self.PATH) as fd:
				alpha = fd.read().strip()
		except OSError:
			return  # Some receivers have no OSD alpha control.
		if alpha and alpha != "255" and self.write("255"):
			self.original = alpha

	def write(self, alpha):
		try:
			with open(self.PATH, "w") as fd:
				fd.write(alpha)
		except OSError as err:
			print(f"[{MODULE_NAME}] Unable to set OSD alpha: {err}")
			return False
		return True

	def restore(self):
		if self.original is not None:
			self.write(self.original)


class PictureCenterFS7(Screen, HelpableScreen):
	def __init__(self, session):
		self.skin = load_skin("pcfs")
		find_pictures()
		Screen.__init__(self, session)
		self.osdAlpha = OsdAlpha(self)
		self.skinName = "PictureCenterFS7"
		HelpableScreen.__init__(self)
		self["pcfsKeyActions"] = HelpableActionMap(self, "pcfsKeyActions",
		{
				"cancel": (self.KeyExit, _("Close PictureCenterFS")),
				"red": (self.KeyRed, _("Filelist or Filemenu")),
				"green": (self.KeyGreen, _("Play Slideshow")),
				"play": (self.KeyGreen, _("Play Slideshow")),
				"playpause": (self.KeyGreen, _("Play Slideshow")),
				"yellow": (self.KeyYellow, _("Thumbs")),
				"blue": (self.KeyBlue, _("Show Pictures")),
				"ok": (self.KeyOk, _(default_ok.value)),
				"menu": (self.showMainMenu, _("Show Menu")),
				"info": (self.StartExif, _("Show Exif-Data")),
				"0": (self.make, _("Make Bookmark")),
				"Back": (self.sel_sort, _("other sort")),
				"rewind": (self.sel_sort, _("other sort")),
				"For": (self.sel_sort, _("other sort")),
				"fastfor": (self.sel_sort, _("other sort")),
		}, -1)
		self.ThumbTimer = eTimer()
		self.ThumbTimer.callback.append(self.showThn)
		self.exiting = False
		self.st_aktiv = True  # the bookmarks are shown, not a directory
		self.art = ""
		self.pfad = ""
		self.bookmark_index = 0
		self.list = []
		self.marker_listen = []
		self.mounter = None
		for name in ("bgr2", "thumb", "button_menu", "button_help", "button_epg", "button_ok", "button_0", "button_red", "button_green", "button_yellow", "button_blue"):
			self[name] = Pixmap()
		for name in ("key_ok", "key_0", "key_red", "key_green", "key_yellow", "key_blue", "key_sort", "dats"):
			self[name] = Label("")
		self["Bez_sort"] = Label(_("sorted by") + ":")
		self["thumb"].hide()
		self["pc_list"] = List([])
		self["pc_list"].onSelectionChanged.append(self.selectionChanged)
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.showPic)
		self.onLayoutFinish.append(self.setConf)
		self.onLayoutFinish.append(self.start)

	def sel_sort(self):
		self.session.openWithCallback(self.sel_sortCallback, ChoiceBox, title="PictureCenterFS - " + _("Sort"), list=[(text, value) for value, text in SORT_FILES])

	def sel_sortCallback(self, ret=None):
		if ret and ret[1] != vollbildsets[4]:
			vollbildsets[4] = ret[1]
			self.set_sortText()
			if not self.st_aktiv:
				self.showDir(self.pfad)

	def start(self):  # the bookmarks
		self.marker_listen = sorted(i for i in listdir(DATAPATH) if i.endswith("_pcfs.txt")) if exists(DATAPATH) else []
		pin, err_pin = LoadPixmap(pics2["pin"]), LoadPixmap(pics2["err_pin"])
		bookmarks = []
		parser = read_data()
		for name in parser.sections():
			if name != "settings":
				values = parser[name]
				path = values.get("path", "/tmp")
				online = int(exists(path))
				read_sub, info, no_movies = (values.get(key, str(default)) == "True" for key, default in (("read_sub", std_read_sub.value), ("infoline", infoline.value), ("videoplay", playvideo.value)))
				index = values.get("index", "0")
				bookmarks.append((path, name, 0, values.get("sortierung", filesort.value).lower(), read_sub, "bookmark", online, info, no_movies, pin if online else err_pin, int(index) if index.isdigit() else 0, values.get("file", "")))
		bookmarks.sort(key=lambda x: x[1].lower())
		online = int(exists(default_dir.value))
		self.list = [
			(default_dir.value, _("select DIR"), None, filesort.value, "True", "dirs", 1, None, infoline.value, LoadPixmap(pics2["ordner"]), 0),
			(default_dir.value, _("Default dir"), 0, filesort.value, False, "bookmark", online, infoline.value, playvideo.value, pin if online else err_pin, 0)
		] + bookmarks
		if list_func.value and (self.marker_listen or self.marked()):
			txt_pin = LoadPixmap(pics2["txt_pin"])
			self.list.append((MARKFILE, _("Marked pictures"), 0, "all", False, "filelist", 1, True, False, txt_pin, 0))
			for x in self.marker_listen:
				self.list.append((join(DATAPATH, x), x, 0, "all", False, "filelist", 1, infoline.value, playvideo.value, txt_pin, 0))
		back = not self.st_aktiv
		self.st_aktiv = True
		self["pc_list"].setList(self.list)
		if back:
			self["pc_list"].setIndex(min(self.bookmark_index, len(self.list) - 1))
		self.selectionChanged()
		self.setTitle(f"PictureCenterFS {__version__}")

	def marked(self):
		return exists(MARKFILE) and getsize(MARKFILE) > 0

	def KeyExit(self):
		if not self.st_aktiv:
			self.start()
			return
		self.exiting = True
		self.ThumbTimer.stop()
		for name in [BACKGROUND] + [f"/tmp/changed{number}{typ}" for number in ("", "2") for typ in TYPE_PIC]:
			if exists(name):
				remove(name)
		self.close()

	def set_sortText(self):
		self["key_sort"].setText(dict(SORT_PICTURES).get(vollbildsets[4], ""))

	def set_buttons(self, ok="", info=False, **texts):
		self["key_ok"].setText(ok)
		for name in ("red", "green", "yellow", "blue", "0"):
			text = texts.get(f"key_{name}", "")
			self[f"key_{name}"].setText(text)
			self.set_visible(f"button_{name}", text)
		self.set_visible("button_epg", info)

	def set_visible(self, name, visible):
		if visible:
			self[name].show()
		else:
			self[name].hide()

	def selectionChanged(self):
		global vollbildsets
		current = self["pc_list"].getCurrent()
		if self.exiting or not current:
			return
		self.art = current[5]
		if self.st_aktiv:
			if self.art == "dirs" or current[1] == _("Default dir"):
				vollbildsets = [fullbildsort.value, infoline.value, playvideo.value, "True", filesort.value]
			else:
				vollbildsets = [current[3], current[7], current[8], current[4], current[3]]
		self.set_sortText()
		self["dats"].setText(current[8] if self.art == "file" else "")
		self["thumb"].hide()
		self.ThumbTimer.stop()
		pictures = {"key_green": _("Slideshow"), "key_yellow": _("Thumbs"), "key_blue": _("Show Pictures"), "info": True}
		if self.art == "file":
			self.set_buttons(_("Show"), key_red=_("FileMenu"), **pictures)
			self.ThumbTimer.start(thumbdelaying.value, True)
		elif self.art == "dir":
			self.set_buttons(_(default_ok.value), key_red=_("Folder- and Filelist"), key_0=_("Make Bookmark"), **pictures)
		elif self.art in ("back", "ouverDir"):
			text = _("back to Bookmarks") if self.art == "back" else _("Parent Directory")
			self.set_buttons(text, key_blue=text)
		elif self.art == "dirs":
			self.set_buttons()
		elif current[6]:
			self.set_buttons(_(default_ok.value), key_red=_("Folder- and Filelist"), **pictures)
		else:
			self.set_buttons(key_green=_("Refresh mounts"))

	def mount_restart(self):
		self.mounter = AutoMount(self.reload_bookmarks)

	def reload_bookmarks(self):
		if not self.exiting and self.st_aktiv:
			name = self["pc_list"].getCurrent()[1]
			self.start()
			self["pc_list"].setIndex(next((i for i, x in enumerate(self.list) if x[1] == name), 0))

	def KeyRed(self):
		current = self["pc_list"].getCurrent()
		if self.art in ("dir", "bookmark", "ouverDir", "filelist"):
			self.showDir(current[0], current[11] if current[1] == "last_path" else None)
		elif self.art == "file":
			self.session.openWithCallback(self.KeyRed2, PictureCenterFS7_Filemenu, current[0])

	def KeyRed2(self, edit=0):
		if edit:
			index = self["pc_list"].getIndex()
			file = self["pc_list"].getCurrent()[0]
			if is_marks(self.pfad) and not exists(file):  # deleted or moved
				read_marks(self.pfad, None, file)
			self.showDir(self.pfad)
			self["pc_list"].setIndex(next((i for i, x in enumerate(self["pc_list"].list) if x[0] == file), min(index, self["pc_list"].count() - 1)))

	def showPictures(self, slideshow):
		current = self["pc_list"].getCurrent()
		if self.art == "file":
			path = self.pfad
			files = list_pictures(path)
			index = next((i for i, x in enumerate(files) if x[0] == current[0]), 0)
			self.session.openWithCallback(self.nopic, Pic_Full_View3, path, index, files, slideshow)
		else:
			self.session.openWithCallback(self.nopic, Pic_Full_View3, current[0], 0 if slideshow else current[10], None, slideshow)

	def KeyGreen(self):
		if self.art == "bookmark" and not self["pc_list"].getCurrent()[6]:
			self.mount_restart()
		elif self.art in ("bookmark", "filelist", "dir", "file"):
			self.showPictures(1)

	def KeyYellow(self):
		if self.art in ("bookmark", "filelist", "dir"):
			self.session.openWithCallback(self.nopic, Pic_Thumb, 0, self["pc_list"].getCurrent()[0])
		elif self.art == "file":
			self.session.openWithCallback(self.nopic, Pic_Thumb, 0, self.pfad)

	def KeyBlue(self):
		if self.art in ("bookmark", "filelist", "dir", "file"):
			self.showPictures(0)
		else:
			self.KeyOk()

	def KeyOk(self):
		current = self["pc_list"].getCurrent()
		if self.art == "back":
			self.start()
		elif self.art in ("dir", "dirs", "ouverDir"):
			self.showDir(current[0])
		elif self.art == "file":
			self.showPictures(0)
		elif not current[6]:
			self.session.open(MessageBox, _("If a connected drive is not ready, please connect it or turn it on.\n\nWhen the device is ready, please select 'Refresh mounts' in the menu."), MessageBox.TYPE_INFO, timeout=3, close_on_any_key=True)
		elif default_ok.value == "Show Pictures":
			self.KeyBlue()
		elif default_ok.value == "Diashow":
			self.KeyGreen()
		else:
			self.KeyRed()

	def nopic(self, call=None):
		self.osdAlpha.disableTransparency()
		if not self.st_aktiv:
			self.KeyRed2(1)  # pictures can be changed, copied or deleted in the full screen
		elif list_func.value and self.marked() and not any(x[0] == MARKFILE for x in self.list):
			self.reload_bookmarks()  # show the entry of the pictures that were just marked
		if call == 2:
			self.session.open(MessageBox, _("No pictures in this directory"), MessageBox.TYPE_INFO, timeout=3, close_on_any_key=True)

	def showMainMenu(self):
		menu = []
		selected = self["pc_list"].getCurrent()
		if selected is not None:
			if selected[5] == "file":
				menu.append((_("file-actions"), self.KeyRed))
			if selected[5] == "dir":
				menu.append((_("Make Bookmark of selected dir"), self.make))
			elif selected[5] == "bookmark" and selected[1] != _("Default dir"):
				menu.append((_("Edit / Delete Bookmark"), self.edit))
			menu.append((_("Settings"), self.showConfig))
			menu.append((_("New Bookmark"), self.new))
			if list_func.value:
				menu.append((_('Options for picture lists'), self.showMarkerMenu))
			menu.append((_("Refresh mounts"), self.mount_restart))
			menu.append((_('Backup ConfFS-Dir'), self.backup))
			menu.append((_('Restore ConfFS-Dir'), self.restore))
			menu.append((_("About"), self.showAbout))
			self.session.openWithCallback(self.menuCallback, ChoiceBox, title="PictureCenterFS - " + _("Menu"), list=menu)

	def showMarkerMenu(self):
		menu = [(_('Empty temporary marked list'), self.leere_marks), (_('Save temporary marked list'), self.save_marks)]
		if self.marker_listen:
			menu.append((_('Delete saved list'), self.delete_marks))
		self.session.openWithCallback(self.menuCallback, ChoiceBox, title="PictureCenterFS - " + _("Options for picture lists"), list=menu)

	def menuCallback(self, choice):
		if choice is not None:
			choice[1]()

	def backup(self):
		backup(self.session).backup()

	def restore(self):
		backup(self.session).restore()

	def showConfig(self):
		self.session.openWithCallback(self.settings_back, PictureCenterFS7_Setup2)

	def settings_back(self, *args):
		load_settings()  # also without saving: the changed values are discarded
		self.setConf()
		if self.st_aktiv:
			self.start()
		else:
			self.showDir(self.pfad)

	def new(self):
		self.session.openWithCallback(self.edit_back, PictureCenterFS7_Edit)

	def edit(self):
		self.session.openWithCallback(self.edit_back, PictureCenterFS7_Edit, name=self["pc_list"].getCurrent()[1])

	def make(self):
		path = self["pc_list"].getCurrent()[0]
		if isdir(path):
			self.session.open(PictureCenterFS7_Edit, path=path)
		else:
			self.session.open(MessageBox, _("no valid directory"), MessageBox.TYPE_INFO, timeout=3, close_on_any_key=True)

	def edit_back(self, *args):
		if self.st_aktiv:
			self.start()

	def showDir(self, path, file=None):  # file: select this one
		if self.st_aktiv:
			self.bookmark_index = self["pc_list"].getIndex()
		old, self.pfad = "" if self.st_aktiv else self.pfad, path
		sort = vollbildsets[4]
		entries = [("Bookmarks", _("back to Bookmarks"), None, sort, False, "back", 1, None, "", LoadPixmap(pics2["pin"]), 0)]
		if is_marks(path):
			dirs, files = [], read_marks(path)
		else:
			parent = join(dirname(path.rstrip("/")) or "/", "")
			entries.append((parent, "<" + _("Parent Directory") + ">", None, sort, std_read_sub.value, "ouverDir", 1, 0, "", LoadPixmap(pics2["up"]), 0))
			dirs, files = list_files(path, True)
		dir_png, file_png = LoadPixmap(pics2["ordner"]), LoadPixmap(pics2["pic"])
		entries += [(x[0], x[1], None, sort, x[3], "dir", 1, x[6], "", dir_png, 0) for x in dirs]
		first = len(entries)
		entries += [(x[0], x[1], None, x[2], x[3], "file", 1, x[6], x[7], file_png, 0) for x in files]
		self.st_aktiv = False
		self["pc_list"].setList(entries)
		if old != path:  # a level higher: select the directory that was left
			self["pc_list"].setIndex(next((i for i, x in enumerate(entries) if x[5] == "dir" and x[0] == old), 0))
		for i, x in enumerate(files):
			if x[0] == file:
				self["pc_list"].setIndex(first + i)
		self.selectionChanged()

	def showPic(self, picInfo=""):
		ptr = self.picload.getData()
		if ptr is not None and self.art == "file":
			self["thumb"].instance.setPixmap(ptr)
			self["thumb"].show()

	def showThn(self):
		pic = self["pc_list"].getCurrent()[0]
		if self.art == "file" and pic.lower().endswith(TYPE_PIC + TYPE_MOV):
			if pic.lower().endswith(TYPE_MOV):
				pic = MOVIE_PIC
			if thumbquali.value == 0:
				self.picload.getThumbnail(pic)
			else:
				self.picload.startDecode(pic)

	def setConf(self):
		size = self["thumb"].instance.size()
		self.picload.setPara((size.width(), size.height(), 1, 1, cache.value, int(resize.value), bgcolor.value))
		if bgcolor.value in ("skin", "transparent"):
			self["bgr2"].instance.setTransparent(1)
			self["bgr2"].hide()
		elif bgcolor.value != "skin0":
			show_background(self["bgr2"], self["bgr2"].instance.size().width(), self["bgr2"].instance.size().height(), bgcolor.value)
			self["bgr2"].show()

	def StartExif(self):
		path = self["pc_list"].getCurrent()[0]
		if self.art == "file":
			show_exif(self.session, path, read_exif(path) if path.lower().endswith(TYPE_PIC) else None)
		elif self.art in ("dir", "bookmark", "ouverDir", "filelist"):
			text = str(len(list_pictures(path))) + " " + _("pictures in") + "\n" + path
			self.session.open(MessageBox, text, MessageBox.TYPE_INFO, timeout=3, close_on_any_key=True)

	def leere_marks(self):
		with open(MARKFILE, "w"):
			pass
		self.reload_bookmarks()

	def save_marks(self):
		self.session.openWithCallback(self.save_marks2, VirtualKeyBoard, title=_("Enter File-Name:"), text="")

	def save_marks2(self, name=None):
		name = (name or "").replace("/", "").split(".")[0].strip()
		if name:
			self.safe_name = f"{name}_pcfs.txt"
			if exists(join(DATAPATH, self.safe_name)):
				self.session.openWithCallback(self.save_marks3, MessageBox, _("The file already exists in this path, overwrite?"), MessageBox.TYPE_YESNO, default=False)
			else:
				self.save_marks3(True)

	def save_marks3(self, answer):
		if answer:
			save_mark(self.session, self.safe_name)
			self.edit_back()

	def delete_marks(self):
		listen = [(x, join(DATAPATH, x)) for x in self.marker_listen]
		self.session.openWithCallback(self.delete_marks2, ChoiceBox, title="PictureCenterFS - " + _("Delete picture list file"), list=listen)

	def delete_marks2(self, answer):
		if answer:
			self.del_file = answer[1]
			self.session.openWithCallback(self.delete_marks3, MessageBox, _("File") + "\n" + answer[0] + "\n" + _("really delete?"), MessageBox.TYPE_YESNO, default=False)

	def delete_marks3(self, answer):
		if answer:
			if exists(self.del_file):
				remove(self.del_file)
			self.start()

	def showAbout(self):
		self.session.open(MessageBox, f"PictureCenterFS {__version__}\n" + _("Author") + ": shadowrider\nPy3-Version: Mr.Servo\n", MessageBox.TYPE_INFO, timeout=10, close_on_any_key=True)


class PictureCenterFS7_Edit(Screen, ConfigListScreen, HelpableScreen):
	def __init__(self, session, name="", path=""):  # name: edit this bookmark, path: directory for a new one
		self.skin = load_skin("pcFS_setup")
		self.name = name
		parser = read_data()
		values = parser[name] if name and parser.has_section(name) else {}
		sort = values.get("sortierung", filesort.value).lower()
		self.conf_name = NoSave(ConfigText(default=name, fixed_size=False))
		self.conf_path = NoSave(ConfigText(default=values.get("path", path), fixed_size=False))
		self.conf_sortierung = NoSave(ConfigSelection(default=sort if sort in dict(SORT_PICTURES) else "name", choices=list(SORT_PICTURES)))
		self.conf_read_subdirs = NoSave(ConfigEnableDisable(default=values.get("read_sub", "True") == "True"))
		self.conf_infoline = NoSave(ConfigEnableDisable(default=values.get("infoline", "True") == "True"))
		self.conf_videoplay = NoSave(ConfigEnableDisable(default=values.get("videoplay", "True") == "True"))
		Screen.__init__(self, session)
		self.skinName = "PictureCenterFS7_Edit"
		HelpableScreen.__init__(self)
		self["key_red"] = Label(_("Delete") if name else "")
		self["balken"] = Label("")
		self["key_green"] = Label(_("Save"))
		self["key_yellow"] = Label("")
		self["key_blue"] = Label("")
		for color in ("pic_red", "pic_green", "pic_yellow", "pic_blue", "bgr2"):
			self[color] = Pixmap()
		for color in ("pic_yellow", "pic_blue") if name else ("pic_red", "pic_yellow", "pic_blue"):
			self[color].hide()
		self["pcfsKeyActions"] = HelpableActionMap(self, "pcfsKeyActions",
		{
			"green": (self.save, _("Save")),
			"ok": (self.ok_button, _("edit selected")),
			"red": (self.red_button, _("Delete")),
			"cancel": (self.close, _("Close"))
		}, -2)
		self.setTitle("PictureCenterFS - " + (_("Edit Bookmark") if name else _("New Bookmark")))
		ConfigListScreen.__init__(self, [
			getConfigListEntry(_(" >> select and press OK to edit >>"), ConfigNothing()),
			getConfigListEntry(_("Bookmark-Name:"), self.conf_name),
			getConfigListEntry(_("Picture-Path:"), self.conf_path),
			getConfigListEntry(_("Read subdirectories"), self.conf_read_subdirs),
			getConfigListEntry(_("Picture Sorting:"), self.conf_sortierung),
			getConfigListEntry(_("Show Infoline"), self.conf_infoline),
			getConfigListEntry(_("Ignore video:"), self.conf_videoplay)
		], session=self.session)

	def ok_button(self):
		current = self["config"].getCurrent()[1]
		if current == self.conf_path:
			self.session.openWithCallback(self.call_path, BackupLocationBox, _("Please select the Bookmark path..."), self.conf_path.value)
		elif current == self.conf_name:
			self.session.openWithCallback(self.texteingabeFinished, VirtualKeyBoard, title=_("Enter Bookmark-Name:"), text=self.conf_name.value)

	def texteingabeFinished(self, ret):
		if ret is not None:
			self.conf_name.value = ret.strip()

	def call_path(self, call):
		if call:
			self.conf_path.value = call

	def red_button(self):
		if self.name:
			self.session.openWithCallback(self.delete2, MessageBox, self.name + "\n" + _("Really delete the bookmark?"), MessageBox.TYPE_YESNO, default=False)

	def delete2(self, answer):
		if answer:
			parser = read_data()
			parser.remove_section(self.name)
			write_data(parser)
			self.close()

	def save(self):
		name = self.conf_name.value.strip()
		if not name:
			self.session.open(MessageBox, _("No Name!"), MessageBox.TYPE_ERROR, timeout=3, close_on_any_key=True)
		elif name in ("settings", "DEFAULT"):  # sections with another meaning in the data file
			self.session.open(MessageBox, _("Name already exists or not allowed"), MessageBox.TYPE_ERROR, timeout=3, close_on_any_key=True)
		elif not isdir(self.conf_path.value):
			self.session.open(MessageBox, _("Path failed"), MessageBox.TYPE_ERROR, timeout=3, close_on_any_key=True)
		elif not list_files(self.conf_path.value)[1]:
			self.session.openWithCallback(self.no_pic, MessageBox, _("No pictures in this directory"), MessageBox.TYPE_YESNO, default=False)
		else:
			self.save1()

	def no_pic(self, answer):
		if answer:
			self.save1()

	def save1(self):
		name = self.conf_name.value.strip()
		if name != self.name and read_data().has_section(name):
			self.session.openWithCallback(self.save2, MessageBox, name + "\n" + _("Bookmark exists, overwrite?"), MessageBox.TYPE_YESNO, default=False)
		else:
			self.save2(True)

	def save2(self, answer):
		if answer:
			name = self.conf_name.value.strip()
			parser = read_data()
			parser.remove_section(self.name)
			parser.remove_section(name)
			parser.add_section(name)
			parser.set(name, "path", self.conf_path.value)
			parser.set(name, "read_sub", str(self.conf_read_subdirs.value))
			parser.set(name, "sortierung", self.conf_sortierung.value)
			parser.set(name, "infoline", str(self.conf_infoline.value))
			parser.set(name, "videoplay", str(self.conf_videoplay.value))
			write_data(parser)
			self.close()


class PictureCenterFS7_Setup2(Screen, ConfigListScreen, HelpableScreen):
	AREAS = [("0", _("main")), ("1", _("Default for full screen and diashow")), ("2", _("Infoline")), ("3", _("Thumbnails")), ("4", _("Screensaver"))]

	def __init__(self, session):
		self.skin = load_skin("pcFS_setup")
		Screen.__init__(self, session)
		self.skinName = "PictureCenterFS7_Setup2"
		HelpableScreen.__init__(self)
		self.auswahl = NoSave(ConfigSelection(default="0", choices=list(self.AREAS)))
		self.fake_entry = NoSave(ConfigNothing())
		self["key_red"] = Label(_("Cancel"))
		self["balken"] = Label("")
		self["key_green"] = Label(_("Save"))
		self["key_yellow"] = Label("")
		self["key_blue"] = Label("")
		for name in ("pic_red", "pic_green", "pic_yellow", "pic_blue", "bgr2"):
			self[name] = Pixmap()
		self["pic_yellow"].hide()
		self["pic_blue"].hide()
		self.onChangedEntry = []
		self["pcfsKeyActions"] = HelpableActionMap(self, "pcfsKeyActions",
				{
				"green": (self.save, _("Save")),
				"red": (self.keyCancel, _("Cancel")),
				"ok": (self.ok_button, _("edit if possible")),
				"cancel": (self.keyCancel, _("Cancel and close")),
				}, -2)
		self.refresh()
		self.setTitle("PictureCenterFS " + _("Settings"))
		ConfigListScreen.__init__(self, self.liste, on_change=self.reloadList)
		if self.set_help not in self["config"].onSelectionChanged:
			self["config"].onSelectionChanged.append(self.set_help)

	def refresh(self):
		liste = [
			getConfigListEntry(_("Select Options area") + " (< >)", self.fake_entry),
			getConfigListEntry(_("Show options for:"), self.auswahl)
		]
		if self.auswahl.value == "1":
			liste.append(getConfigListEntry(_("(more settings in Bookmarks)"), self.fake_entry))
		liste.append(getConfigListEntry("", self.fake_entry))
		if self.auswahl.value == "0":
			liste += [
				getConfigListEntry(_("Show in mainmenu"), config.plugins.PictureCenterFS.hauptmenu),
				getConfigListEntry(_("Picture Sorting:"), filesort),
				getConfigListEntry(_("Exclude if in name:"), excludeconf),
				getConfigListEntry(_("CH+ button action"), ch_tast),
				getConfigListEntry(_("default action for 'OK'"), default_ok),
				getConfigListEntry(_("Default dir"), default_dir),
				getConfigListEntry(_("Read subdirectories"), std_read_sub),
				getConfigListEntry(_("Ignore video:"), playvideo),
				getConfigListEntry(_("Background"), bgcolor),
				getConfigListEntry(_("Turn off GUI transparency"), osd_alpha_off),
				getConfigListEntry(_("Picture-list functions"), list_func),
				getConfigListEntry(_("Activate Screensaver-Plugin"), saver_on)
			]
		elif self.auswahl.value == "4":
			liste += [
				getConfigListEntry("   " + _("Path for pictures"), saver_path),
				getConfigListEntry("   " + _("Order"), saver_random),
				getConfigListEntry("   " + _("Show from subdirs"), saver_subdirs)
			]
		elif self.auswahl.value == "1":
			liste.append(getConfigListEntry(_("Show symbol for play and random"), symbols))
			if symbols.value:
				liste.append(getConfigListEntry(_("Hide symbols after (sec.)"), symbols_ah))
			liste.append(getConfigListEntry(_("Show Picture Name in Display:"), show_name))
			liste.append(getConfigListEntry(_("Sizes and positions"), fromskin))
			if fromskin.value == 2:
				liste.append(getConfigListEntry(_("Image distance to the edge"), framesize))
			liste += [
				getConfigListEntry(_("Picture Sorting:"), fullbildsort),
				getConfigListEntry(_("What to do at the end (not random)"), loop2),
				getConfigListEntry(_("What to do at the end (random play)"), loop3),
				getConfigListEntry(_("Slideshow Interval (sec.)"), slidetime),
				getConfigListEntry(_("Slide effect"), slideeffekt),
				getConfigListEntry(_("Cancel loading after (sec.)"), maxtime),
				getConfigListEntry(_("Auto-Rotate"), a_rotate),
				getConfigListEntry(_("Start size of the zoom"), zoomsize)
			]
		elif self.auswahl.value == "2":
			liste.append(getConfigListEntry(_("Show Infoline"), infoline))
			liste.append(getConfigListEntry(_("Info Color"), textcolor))
			if fromskin.value == 2:
				liste.append(getConfigListEntry(_("Infoline distance left, top") + "(100=0)", distance_infoline2))
				liste.append(getConfigListEntry(_("Infoline Backgroundcolor"), z1_bgcolor))
				liste.append(getConfigListEntry(_("Size for Info"), info_size))
		elif self.auswahl.value == "3":
			liste += [
				getConfigListEntry(_("Thumbnail in filelist"), thumbquali),
				getConfigListEntry(_("Thumbnail delay (ms)"), thumbdelaying),
				getConfigListEntry(_("Cache Thumbnails"), cache),
				getConfigListEntry(_("Thumb size"), thumbsize),
				getConfigListEntry(_("Number of pages to jump"), sprungzahl),
				getConfigListEntry(_("Text size"), thumbtxtsize),
				getConfigListEntry(_("Text color"), thumbtxtcol),
				getConfigListEntry(_("Back color"), thumbbackcol),
				getConfigListEntry(_("Scaling Mode"), resize)
			]
		self.liste = liste

	def reloadList(self):
		self.refresh()
		self["config"].setList(self.liste)
		self.set_help()

	def current(self):
		current = self["config"].getCurrent()
		return current and current[1]

	def set_help(self):
		current = self.current()
		if current == self.auswahl:
			text = _("Press OK") + ", " + _("Select with left / right")
		elif current in (z1_bgcolor, bgcolor, thumbbackcol):
			text = _("Select with left / right") + " " + _("color or transparent")
		elif current in (default_dir, saver_path):
			text = _("Press OK")
		elif current == excludeconf:
			text = _("Files and directories with one of these terms in the name are not shown\nseparate several terms with comma (OK to edit)")
		else:
			text = _("Select with left / right") + " " + _("or change the entry")
		self["balken"].setText(text)

	def keyCancel(self):
		self.session.openWithCallback(self.cancelConfirm, MessageBox, _("Really close without saving settings?"), MessageBox.TYPE_YESNO, default=False)

	def cancelConfirm(self, result):
		if result:
			config.plugins.PictureCenterFS.hauptmenu.cancel()
			self.close()

	def ok_button(self):
		current = self.current()
		if current == default_dir:
			self.session.openWithCallback(self.call_path, BackupLocationBox, _("Please select the default dir..."), default_dir.value)
		elif current == saver_path:
			self.session.openWithCallback(self.call_path, BackupLocationBox, _("Please select dir..."), saver_path.value)
		elif current == self.auswahl:
			self.session.openWithCallback(self.lCallback, ChoiceBox, list=[(text, value) for value, text in self.AREAS])
		elif current == excludeconf:
			self.session.openWithCallback(self.texteingabeFinished, VirtualKeyBoard, title=_("Do not show if in the name (separate with comma):"), text=excludeconf.value)

	def texteingabeFinished(self, ret):
		if ret is not None:
			excludeconf.value = ret

	def lCallback(self, call):
		if call:
			self.auswahl.value = call[1]
			self.reloadList()

	def call_path(self, call):
		if call:
			self.current().value = call
			self.reloadList()

	def save(self):
		config.plugins.PictureCenterFS.hauptmenu.save()
		save_settings()
		self.close()


class Show_Exif(Screen):
	NAMES = ("filename", "EXIF-Version", "Make", "Camera", "Date/Time", "Width / Height", "Flash used", "Orientation", "User Comments", "Metering Mode", "Exposure Program", "Light Source", "CompressedBitsPerPixel", "ISO Speed Rating", "X-Resolution", "Y-Resolution", "Resolution Unit", "Brightness", "Exposure Time", "Exposure Bias", "Distance", "CCD-Width", "ApertureFNumber")

	def __init__(self, session, exiflist, path):  # exiflist: read_exif() or the list of ePicLoad.getInfo()
		self.skin = load_skin("pcFS_exif")
		Screen.__init__(self, session)
		self.skinName = "Show_Exif"
		self.path = path
		self["key_red"] = StaticText(_("Close"))
		self["thumb"] = Pixmap()
		self["scrolltext"] = Label(_("scroll with right / left"))
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.showPic)
		values = [(_("Name: "), basename(path)), (_("Path: "), join(dirname(path), ""))]
		comment = ""
		for name, value in exiflist.items() if isinstance(exiflist, dict) else list(zip(self.NAMES, exiflist))[1:]:
			text = self.toText(name, value)
			if text and name != "MakerNote":
				values.append((name, text))
				if name in ("UserComment", "User Comments"):
					comment = text
		self["menu"] = List([])
		self.lines = values
		self["comment"] = StaticText(comment)
		self["actions"] = ActionMap(["SetupActions", "ColorActions"],
		{
				"cancel": self.close,
				"red": self.close,
		}, -1)
		self.onLayoutFinish.append(self.layoutFinished)

	def toText(self, name, value):
		if isinstance(value, bytes):
			code = value[:8].rstrip(b"\0") if name == "UserComment" else b""
			if code in (b"ASCII", b"UNICODE", b"JIS"):
				value = value[8:]
			value = value.decode("utf-16" if code == b"UNICODE" and value[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")
			if "\ufffd" in value:
				return ""  # binary data
		return str(value).replace("UNICODE", "").replace("\0", "").strip()

	def layoutFinished(self):
		self["menu"].setList(self.lines)  # openATV scales only lists that are filled after the layout.
		self.setTitle(_("Info") + ": " + basename(self.path))
		size = self["thumb"].instance.size()
		self.picload.setPara((size.width(), size.height(), 1, 1, cache.value, int(resize.value), bgcolor.value))
		self.picload.startDecode(self.path)

	def showPic(self, picInfo=""):
		ptr = self.picload.getData()
		if ptr is not None:
			self["thumb"].instance.setPixmap(ptr)
			self["thumb"].show()


class Pic_Thumb(Screen, HelpableScreen):
	spaceX = 35
	spaceY = 30

	def __init__(self, session, lastindex, path):
		self.path = path
		self.filelist = list_pictures(path)
		self.maxentry = len(self.filelist) - 1
		self.index = max(0, min(lastindex, self.maxentry))
		self.currPage = -1
		self.color = thumbbackcol.value
		width, height = getDesktop(0).size().width(), getDesktop(0).size().height()
		size = min(int(thumbsize.value), height - self.spaceY)
		self.thumbsX = max(1, width // (self.spaceX + size))
		self.thumbsC = self.thumbsX * max(1, height // (self.spaceY + size))  # all thumbnails of a page
		self.fertig = 1
		self.setSkin(width, height, size)
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		self["pcfsKeyActions"] = HelpableActionMap(self, "pcfsKeyActions",
		{
				"record": (self.mark_list, _("Add to marked list") if list_func.value else _("not activated")),
				"cancel": (self.Exit, _("back to Bookmarks")),
				"ok": (self.KeyOk, _("Open selected picture")),
				"left": (self.key_left, _("left")),
				"right": (self.key_right, _("right")),
				"up": (self.key_up, _("Up")),
				"down": (self.key_down, _("Down")),
				"info": (self.StartExif, _("Show Exif-Data")),
				"green": (self.slideshow, _("Play Slideshow")),
				"play": (self.slideshow, _("Play Slideshow")),
				"playpause": (self.slideshow, _("Play Slideshow")),
				"blue": (self.show_pictures, _("Show Pictures")),
				"prevBouquet": (self.next_page, _("Next Page")),
				"nextBouquet": (self.prev_page, _("Previous page")),
				"Back": (self.first_page, _("First Page")),
				"For": (self.last_page, _("Last Page")),
				"rewind": (self.zehnback_page, str(sprungzahl.value) + _(" Pages back")),
				"fastfor": (self.zehnvor_page, str(sprungzahl.value) + _(" Pages forward")),
		}, -1)
		self.setTitle("PictureCenterFS - " + _("Thumbs"))
		self["frame1"] = Label()
		self["frame2"] = Label()
		for x in range(self.thumbsC):
			self[f"label{x}"] = StaticText()
			self[f"date{x}"] = StaticText()
			self[f"thumb{x}"] = Pixmap()
		self.Thumbnaillist = []  # state (0 = open, 1 = loading, 2 = shown), number of the widget, file
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.showPic)
		self.ThumbTimer = eTimer()
		self.ThumbTimer.callback.append(self.showPic)
		if self.filelist:
			self.onLayoutFinish.append(self.setPicloadConf)
		else:
			self.close(2)

	def setSkin(self, width, height, size):
		font = thumbtxtsize.value
		line = font + 6
		text = thumbtxtcol.value
		dates = "date" in vollbildsets[4]
		self.positionlist = []
		content = []
		for x in range(self.thumbsC):
			left = self.spaceX + x % self.thumbsX * (self.spaceX + size)
			top = self.spaceY + x // self.thumbsX * (self.spaceY + size)
			self.positionlist.append((left, top))
			label = f'position="{left + 5},%d" size="{size - 10},{line}" font="Regular;{font}" zPosition="3" transparent="1" noWrap="1" foregroundColor="{text}"'
			content.append(f'<widget source="label{x}" render="Label" {label % (top + size - line)} />')
			if dates:
				content.append(f'<widget source="date{x}" render="Label" {label % (top + size)} />')
			content.append(f'<widget name="thumb{x}" position="{left + 5},{top + 5}" size="{size - 10},{size - line * 2}" zPosition="3" transparent="1" alphatest="on" />')
		self.skin = f"""<screen position="center,center" size="{width},{height}" flags="wfNoBorder">
			<eLabel position="0,0" zPosition="0" size="{width},{height}" backgroundColor="{self.color}" />
			<widget name="frame1" position="35,34" zPosition="1" size="{size},{size + 9 - line * 2}" backgroundColor="{text}" />
			<widget name="frame2" position="44,44" zPosition="2" size="{size - 10},{size - line * 2}" backgroundColor="{self.color}" />{"".join(content)}</screen>"""

	def setPicloadConf(self):
		size = self["thumb0"].instance.size()
		self.picload.setPara([size.width(), size.height(), 1, 1, cache.value, int(resize.value), self.color])
		self.paintFrame()

	def paintFrame(self):
		page, position = divmod(self.index, self.thumbsC)
		left, top = self.positionlist[position]
		self["frame1"].instance.move(ePoint(left, top))
		self["frame2"].instance.move(ePoint(left + 5, top + 5))
		if self.currPage != page:
			self.currPage = page
			self.newPage()

	def newPage(self):
		self.ThumbTimer.stop()
		self.Thumbnaillist = []
		first = self.currPage * self.thumbsC
		files = self.filelist[first:first + self.thumbsC]
		for x in range(self.thumbsC):
			self[f"thumb{x}"].hide()
			self[f"label{x}"].setText(f"({first + x + 1}) {files[x][1]}" if x < len(files) else "")
			self[f"date{x}"].setText(files[x][7] if x < len(files) else "")
			if x < len(files):
				self.Thumbnaillist.append([0, x, files[x][0]])
		self.showPic()

	def showPic(self, picInfo=""):  # one after another: a finished picture starts the next one
		self.fertig = 0
		for thumb in self.Thumbnaillist:
			if thumb[0] == 1:
				thumb[0] = 2
				ptr = self.picload.getData()
				if ptr is not None:
					self[f"thumb{thumb[1]}"].instance.setPixmap(ptr)
					self[f"thumb{thumb[1]}"].show()
			elif thumb[0] == 0:
				if self.picload.getThumbnail(MOVIE_PIC if thumb[2].lower().endswith(TYPE_MOV) else thumb[2]) == 1:  # busy, try it again
					self.ThumbTimer.start(300, True)
				else:
					thumb[0] = 1
				return
		self.fertig = 1

	def mark_list(self):
		if list_func.value and not is_marks(self.path):
			read_marks(MARKFILE, self.filelist[self.index][0])

	def go(self, index):
		if self.fertig == 1:
			self.index = index
			self.paintFrame()

	def key_left(self):
		self.go(self.index - 1 if self.index else self.maxentry)

	def key_right(self):
		self.go(self.index + 1 if self.index < self.maxentry else 0)

	def key_up(self):
		self.go(self.index - self.thumbsX if self.index >= self.thumbsX else self.maxentry)

	def key_down(self):
		self.go(self.index + self.thumbsX if self.index + self.thumbsX <= self.maxentry else 0)

	def page(self, step):
		index = self.index + step * self.thumbsC
		if index < 0:
			index = self.maxentry
		elif index > self.maxentry:
			index = 0 if self.index // self.thumbsC == self.maxentry // self.thumbsC else self.maxentry  # a shorter last page
		self.go(index)

	def next_page(self):
		self.page(-1 if ch_tast.value == "down" else 1)

	def prev_page(self):
		self.page(1 if ch_tast.value == "down" else -1)

	def first_page(self):
		self.go(0)

	def last_page(self):
		self.go(self.maxentry // self.thumbsC * self.thumbsC)

	def zehnvor_page(self):
		self.go(min(self.maxentry, self.index + sprungzahl.value * self.thumbsC))

	def zehnback_page(self):
		self.go(max(0, self.index - sprungzahl.value * self.thumbsC))

	def StartExif(self):
		path = self.filelist[self.index][0]
		show_exif(self.session, path, None if path.lower().endswith(TYPE_MOV) else read_exif(path))

	def callbackView(self, *args):
		self.filelist = list_pictures(self.path)  # pictures can be deleted or moved in the full screen
		self.maxentry = len(self.filelist) - 1
		if self.filelist:
			self.index = min(self.index, self.maxentry)
			self.currPage = -1
			self.paintFrame()
		else:
			self.Exit()

	def Exit(self):
		self.ThumbTimer.stop()
		self.Thumbnaillist = []
		self.picload.PictureData.get().remove(self.showPic)
		self.close(None)

	def showFull(self, slideshow):
		if self.fertig == 1:
			self.session.openWithCallback(self.callbackView, Pic_Full_View3, self.path, self.index, self.filelist, slideshow)

	def KeyOk(self):
		self.showFull(0)

	def slideshow(self):
		self.showFull(1)

	def show_pictures(self):
		self.showFull(0)


class Pic_Full_View3(Screen, InfoBarSeek, HelpableScreen):
	def __init__(self, session, path, index=0, liste=None, slideshow=0):
		self.skin = load_skin("pcFS_full")
		if not pics2:  # the screensaver is started without the main screen
			find_pictures()
		self.session = session
		self.path = path
		self.with_list = liste is not None
		self.saver = index == "saver"
		if self.saver:
			index = 0
			slideshow = 1
			self.art = saver_random.value
			self.txt = False
			self.filelist = list_saver(path)
		else:
			self.art = vollbildsets[0]
			self.txt = vollbildsets[1]
			self.filelist = list(liste) if self.with_list else list_pictures(path)
		self.markerfile = is_marks(path)
		if path == MARKFILE:
			slideshow = 0
			self.txt = True
		self.slideshow = slideshow if len(self.filelist) > 1 else 0
		self.maxentry = len(self.filelist) - 1
		self.index = self.akt_index = index if index <= self.maxentry else 0
		self.exif = None
		self.akt_file = ""  # the file that is shown
		self.or_file = ""  # the original of a changed picture
		self.load_file = ""
		self.load_pic = None
		self.broken = 0
		self.step = 1
		self.resume = False
		self.im = None
		self.source_typ = ""
		self.symbols_on = symbols.value
		self.onChangedEntry = []
		self.altservice = self.session.nav.getCurrentlyPlayingServiceReference()
		self.zoom_on = False
		self.rotate_index = None
		self.bgcolor = bgcolor.value
		self.rot_source = None
		self.move = 0
		self.v_pause = 0
		self.erststart = 0
		self.pic_fertig = 1
		self.pause = 0
		self.lastindex = None
		Screen.__init__(self, session)
		self.osdAlpha = OsdAlpha(self)
		self.skinName = "Pic_Full_View3"
		self.__event_tracker = ServiceEventTracker(screen=self, eventmap={iPlayableService.evEOF: self.next_from_mov, })
		HelpableScreen.__init__(self)
		InfoBarSeek.__init__(self, actionmap="MediaPlayerSeekActions")
		self["pcfsKeyActions"] = HelpableActionMap(self, "pcfsKeyActions",
		{
				"cancel": (self.Exit, _("Back to Startscreen")),
				"record": (self.mark_list, _("Add to marked list") if list_func.value else _("not activated")),
				"green": (self.PlayPause, _("Slideshow")),
				"yellow": (self.toggle_art, _("toggle Slideshow random/sorted")),
				"play": (self.PlayPause, _("Play Slideshow")),
				"pause": (self.PlayPause, _("Pause / Resume Slideshow")),
				"playpause": (self.PlayPause, _("Pause / Resume Slideshow")),
				"stop": (self.Slide_stop, _("Stop Slideshow")),
				"red": (self.text, _("Show/Hide Text")),
				"left": (self.prevPic, _("Prev. Picture or zoom range left")),
				"right": (self.nextPic, _("Next Picture or zoom range right")),
				"up": (self.zoom_up, _("Zoom range Up")),
				"down": (self.zoom_down, _("Zoom range Down")),
				"menu": (self.Pic_tools, _("Options for selected picture")),
				"info": (self.StartExif, _("Show Exif-Data")),
				"nextBouquet": (self.faster, _("Slide-time faster")),
				"prevBouquet": (self.slower, _("Slide-time slower")),
				"Back": (self.zoomfenster_minus, _("Decrease zoom range")),
				"rewind": (self.zoomfenster_minus, _("Decrease zoom range")),
				"For": (self.zoomfenster_plus, _("Increase zoom range")),
				"fastfor": (self.zoomfenster_plus, _("Increase zoom range")),
				"9": (self.rotat_rechts, _("Rotate 90->")),
				"7": (self.rotat_links, _("Rotate <-90")),
				"4": (self.FLIP_TOP_BOTTOM, _("Flip image horizontally")),
				"2": (self.FLIP_LEFT_RIGHT, _("Flip image vertically")),
				"5": (self.manipulation_exit, _("Undo image changes")),
				"ok": (self.KeyOk, _("Start Zoom")),
				"blue": (self.blue, _("Zoom"))
		}, 0)

		self["txt_zeile"] = Label()
		self["playline"] = ServicePositionGauge(self.session.nav)

		self["pic"] = Pixmap()
		self["pic2"] = Pixmap()
		self["pic2"].hide()
		self["backline"] = Pixmap()
		self["txt_bgr"] = Label()
		self["play_icon"] = Pixmap()
		self["bgr2"] = Pixmap()

		self["klo"] = Pixmap()
		self["klu"] = Pixmap()
		self["kro"] = Pixmap()
		self["kru"] = Pixmap()

		self.load = False
		self.maxTimer = eTimer()
		self.symb_hideTimer = eTimer()
		self.maxtime = maxtime.value
		self.symbol_hide = 0
		if symbols.value is True:
			self.symbol_hide = int(symbols_ah.value)
		self.maxTimer.callback.append(self.load_timeout)
		self.symb_hideTimer.callback.append(self.symb_hide)
		self.currPic = []
		self.currPic3 = None
		self.shownow = True
		self.moveTimer = eTimer()
		self.moveTimer.callback.append(self.movePic)
		self.slideTimer = eTimer()
		self.slideTimer.callback.append(self.ShowPicture2)
		self.slidetime = slidetime.value
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.finish_decode)
		self.setTitle("PictureCenterFS")
		if self.filelist:
			if self.art == "random":
				shuffle(self.filelist)
			self.onLayoutFinish.append(self.setPicloadConf)
		else:
			self.eExit(2)

	def symb_hide(self):
		if self.pause != 1:
			self["play_icon"].hide()
			self.symbols_on = None

	def setPicloadConf(self):
		self.onLayoutFinish.remove(self.setPicloadConf)
		size_w2 = self.instance.size().width()
		size_h = self.instance.size().height()
		self["playline"].hide()
		self.zoom_out()
		self.random_icon = pics2["pcfs_random"]
		self.play_icon = pics2["pcfs_play"]
		self.pause_icon = pics2["pcfs_pause"]
		space = framesize.value
		space_top = distance_infoline2.value[1] - 100
		space_left = distance_infoline2.value[0] - 100
		self.zeil_size = self["play_icon"].instance.size().height()
		symb_size = (0, 0)
		if fromskin.value == 2:
			self.instance.resize(eSize(getDesktop(0).size().width(), getDesktop(0).size().height()))
			self.instance.move(ePoint(0, 0))
			size_w2 = self.instance.size().width()
			size_h = self.instance.size().height()
			if self.symbols_on is True:
				if info_size.value == 2:
					symb_size = (self["play_icon"].instance.size().width(), self["play_icon"].instance.size().height())
				elif info_size.value == 1:
					symb_size = (35, 35)
					self.random_icon = pics2["b_pcfs_random"]
					self.play_icon = pics2["b_pcfs_play"]
					self.pause_icon = pics2["b_pcfs_pause"]
				elif info_size.value == 0:
					symb_size = (25, 25)
			self.zeil_size = symb_size[1]
			self["play_icon"].resize(eSize(symb_size[0], symb_size[1]))
			self["play_icon"].move(ePoint(space_left + 5, space_top + 4))
			text_size = max(20, symb_size[1] - 5)  # there is no symbol size without symbols
			if self.txt is not True:
				self["pic"].resize(eSize(size_w2 - (space * 2), size_h - (space * 2)))
				self["pic"].move(ePoint(space, space))
			else:
				self["pic"].resize(eSize(size_w2 - (space * 2), size_h - symb_size[1] - (space * 2)))
				self["pic"].move(ePoint(space, space + symb_size[1]))

			self["bgr2"].resize(eSize(size_w2 + 50, size_h + 50))
			self["bgr2"].move(ePoint(0, 0))
			if bgcolor.value == "transparent":
				self["bgr2"].hide()
			self["playline"].move(ePoint((size_w2 - 400) // 2, size_h - 50))
			self["txt_zeile"].resize(eSize(size_w2, text_size + 5))
			self["txt_zeile"].instance.setFont(gFont("Regular", text_size))
			self["txt_zeile"].move(ePoint(space_left + symb_size[0] + 10, space_top + 4))
			self["backline"].move(ePoint(space_left, space_top))
			self["backline"].resize(eSize(size_w2 + 100, text_size + 15))
			if textcolor.value != "skin":
				self["txt_zeile"].instance.setForegroundColor(parseColor(textcolor.value))
				self["txt_zeile"].instance.setShadowColor(parseColor("#000000"))
		elif textcolor.value != "skin":
			self["txt_zeile"].instance.setForegroundColor(parseColor(textcolor.value))
		if bgcolor.value not in ("skin", "transparent"):
			show_background(self["bgr2"], size_w2 + 50, size_h + 50, "black" if bgcolor.value == "skin0" else bgcolor.value)
		if self.txt is not True:
			self["txt_zeile"].hide()
			self["backline"].hide()
		elif z1_bgcolor.value == "transparent":
			self["backline"].hide()
		if self.art == "random":
			self.icon = self.random_icon
		else:
			self.icon = self.play_icon
		self["play_icon"].instance.setPixmapFromFile(self.icon)
		if self.slideshow == 0:
			self["play_icon"].hide()
		if self.txt is True:
			self.set_text(_("please wait, loading picture..."))
		self.picload.setPara([self["pic"].instance.size().width(), self["pic"].instance.size().height(), 1, 1, False, 1, self.bgcolor])
		self.start_decode()

	def set_text(self, text=""):
		self["txt_zeile"].setText(text)

	def mark_list(self):
		if list_func.value and not self.markerfile:
			if self.akt_file:
				read_marks(MARKFILE, self.akt_file if self.rotate_index is None else self.or_file)

	def zoom_out(self):
		self.abstand = int(zoomsize.value)
		self.posa = (getDesktop(0).size().width() - self.abstand) // 2
		self.posb = (getDesktop(0).size().height() - self.abstand) // 2
		self.zoom_move()
		self["klo"].hide()
		self["klu"].hide()
		self["kro"].hide()
		self["kru"].hide()
		self.zoom_on = 0

	def rotat_filetest(self, aktion=None):
		if self.move == 0:
			if not self.slideTimer.isActive() and not self.moveTimer.isActive() and self.load is False and self.akt_file:
				changed, changed2 = f"/tmp/changed.{self.source_typ}", f"/tmp/changed2.{self.source_typ}"
				if self.rotate_index is None:
					self.or_file = self.akt_file
					self.rot_source = self.or_file
				elif exists(changed):
					replace(changed, changed2)
					self.rot_source = changed2
				if exists(self.rot_source):
					try:
						self.im = Image.open(self.rot_source)
						if a_rotate.value and self.rot_source == self.or_file:
							self.im = ImageOps.exif_transpose(self.im)  # the picture is shown like this
						if aktion:
							if aktion == 1:
								im = self.im.rotate(270, expand=True)
							elif aktion == 2:
								im = self.im.rotate(90, expand=True)
							else:
								im = self.im.transpose(method=1 if aktion == 3 else 0)
							self.save_changed(im)
							self.rotat2()
					except (OSError, ValueError) as err:
						print(f"[{MODULE_NAME}] edit failed: {err}")
						self.im = None

	def save_changed(self, im):
		options = {}
		if self.source_typ.lower() in ("jpg", "jpeg", "jpe"):
			exif = self.im.getexif()
			exif.pop(0x0112, None)  # the pixels are rotated now, the orientation is not valid anymore
			options = {"quality": 95, "exif": exif}
		im.save(f"/tmp/changed.{self.source_typ}", **options)

	def FLIP_TOP_BOTTOM(self):
		self.rotat_filetest(3)

	def FLIP_LEFT_RIGHT(self):
		self.rotat_filetest(4)

	def rotat_rechts(self):
		self.rotat_filetest(1)

	def rotat_links(self):
		self.rotat_filetest(2)

	def zoom(self):
		if not self.slideTimer.isActive() and self.load is False:
			self.zoom_on = 1
			self["klo"].show()
			self["klu"].show()
			self["kro"].show()
			self["kru"].show()
			self.zoom_move()

	def zoom_rechts(self):
		self.posa += 10
		self.zoom_move()

	def zoom_links(self):
		self.posa -= 10
		self.zoom_move()

	def zoom_up(self):
		self.posb -= 10
		self.zoom_move()

	def zoom_down(self):
		self.posb += 10
		self.zoom_move()

	def zoomfenster_plus(self):
		self.abstand = min(self.abstand + 5, getDesktop(0).size().height() - 40)
		self.zoom_move()

	def zoomfenster_minus(self):
		self.abstand = max(self.abstand - 5, 20)
		self.zoom_move()

	def zoom_move(self):
		for x in (("klo", self.posa, self.posb), ("kro", self.posa + self.abstand, self.posb), ("klu", self.posa, self.posb + self.abstand), ("kru", self.posa + self.abstand, self.posb + self.abstand)):
			self[x[0]].move(ePoint(x[1], x[2]))

	def KeyOk(self):
		if self.move == 0:
			if self.zoom_on == 1:
				self.rotat_filetest()
			if self.rot_source and self.im:
				self.save_changed(self.im.crop(self.zoom_range()))
				self.zoom_out()
				self.rotat2()

	def zoom_range(self):  # the marked part of the screen as a part of the picture, which is centered in its widget
		pos, size = self["pic"].instance.position(), self["pic"].instance.size()
		width, height = self.im.size
		scale = max(width / size.width(), height / size.height())
		x = pos.x() + (size.width() - width / scale) / 2
		y = pos.y() + (size.height() - height / scale) / 2
		left, right = (min(max((self.posa + i - x) * scale, 0), width) for i in (0, self.abstand + 40))
		upper, lower = (min(max((self.posb + i - y) * scale, 0), height) for i in (0, self.abstand + 40))
		if right - left < 1:
			left, right = 0, width
		if lower - upper < 1:
			upper, lower = 0, height
		return int(left), int(upper), int(right), int(lower)

	def blue(self):
		if self.move == 1:
			self.session.open(MessageBox, _("Zoom not available in videos"), MessageBox.TYPE_INFO, timeout=5, close_on_any_key=True)
			return
		if self.slideTimer.isActive() or self.moveTimer.isActive():
			self.PlayPause()
		if not self.slideTimer.isActive() and self.load is False and self.zoom_on == 0:
			self.zoom_on = 1
			self["klo"].show()
			self["klu"].show()
			self["kro"].show()
			self["kru"].show()
		elif self.zoom_on == 1:
			self.KeyOk()

	def rotat2(self):  # show the changed picture, it is the first one of the list until it is saved or undone
		self.im = None
		if self.rotate_index is None:
			changed = f"/tmp/changed.{self.source_typ}"
			self.filelist.insert(0, (changed, changed, "all", True, "file", 1))
			self.maxentry += 1
		self.rotate_index = 0
		self.show_index(0)

	def position(self, file):
		for i, x in enumerate(self.filelist):
			if x[0] == file:
				return i
		return 0

	def show_index(self, index):
		self.slideTimer.stop()
		self.moveTimer.stop()
		self.index = index if 0 <= index <= self.maxentry else 0
		self.erststart = 0
		self.shownow = True
		self.currPic3 = None
		self.broken = 0
		self.start_decode()

	def clear_rotate(self, art=0):
		for name in (f"/tmp/changed.{self.source_typ}", f"/tmp/changed2.{self.source_typ}"):
			if exists(name):
				remove(name)
			self.filelist = [x for x in self.filelist if x[0] != name]
		self.maxentry = len(self.filelist) - 1
		self.rotate_index = None
		self.rot_source = None
		self.im = None
		self.akt_file = self.or_file
		self.akt_index = self.position(self.or_file)
		self.index = self.akt_index
		if art == 2:
			self.next()
		elif art == 1:
			self.prev()
		if art > 0:
			self.show_index(self.index)

	def createSummary(self):
		return pcFSLCDScreen

	def selectionChanged(self):
		if self.filelist:
			name = ""
			num = 1
			if self.currPic:
				name = self.currPic[7]
				num = self.currPic[1]
			play = ""
			if self.slideshow == 1:
				play = ">"
			if self.pause == 1 or self.v_pause == 1:
				play = "II"
			for cb in self.onChangedEntry:
				cb(play, str(self.maxentry + 1), str(num + 1), name)

	def movie_end(self):
		if self.move == 1:
			self["playline"].hide()
			self.session.nav.stopService()
			self.session.nav.playService(self.altservice)
			self.move = 0
			self.v_pause = 0
			if self.txt is True:
				self["txt_zeile"].show()
				if z1_bgcolor.value != "transparent":
					self["backline"].show()

	def ShowPicture(self):
		if self.erststart == 0 and self.symbols_on and self.symbol_hide > 0:
			self.symb_hideTimer.start(int(self.symbol_hide) * 1000)
		self.erststart = 1
		if self.slideTimer.isActive():
			self.slideTimer.stop()
		if self.shownow and self.currPic:
			self.akt_index = self.lastindex = self.currPic[1]
			self.akt_file = self.currPic[8]
			self.shownow = False
			self.source_typ = self.currPic[5]
			if show_name.value:
				self.setTitle(self.currPic[6])
			if self.currPic[4] == "movie":
				self["bgr2"].hide()
				self["backline"].hide()
				self["pic2"].hide()
				self["pic"].hide()
				fileRef = eServiceReference("4097:0:0:0:0:0:0:0:0:0:" + self.currPic[0])
				self.session.nav.playService(fileRef)
				self["txt_zeile"].instance.setTransparent(1)
				self["playline"].show()
				self.move = 1
				self.v_pause = 0
				if self.txt is True:
					self.set_text(self.currPic[6])
			else:
				self.movie_end()
				if bgcolor.value not in ("skin", "transparent"):
					self["bgr2"].show()
				self["pic"].show()
				self["pic"].instance.setPixmap(self.currPic[2])
				self["pic2"].hide()
				self.set_text(self.currPic[0])
				if self.maxentry > 0 and self.slideshow == 1 and self.pause == 0:
					if self.symbols_on:
						self["play_icon"].instance.setPixmapFromFile(self.icon)
					self.slideTimer.startLongTimer(self.slidetime)
			self.selectionChanged()

	def finish_decode(self, picInfo=""):
		name = picInfo.split('\n', 1)[0]
		if self.load_pic is None or (name.startswith("/") and name != self.load_pic):
			return  # belongs to a picture that took too long
		self.maxTimer.stop()
		self.load = False
		self.pic_fertig = 1
		self.load_pic = None
		if not self.filelist:
			return
		if self.filelist[self.index][0] != self.load_file:  # another picture is wanted meanwhile
			self.start_decode()
			return
		text = self.load_file
		text_name = basename(self.load_file)
		pure_name, typ = splitext(text_name)
		number = f"({self.index + 1}/{self.maxentry + 1}) "
		if self.load_file.lower().endswith(TYPE_MOV):
			currPic = [text, self.index, None, "original", "movie", typ[1:], number + text_name, pure_name, self.load_file, None]
		else:
			ptr = self.picload.getData()
			if ptr is None:
				self.load_failed()
				return
			rt = "original"
			if self.rotate_index is not None and self.index == 0:
				rt = "changed"
				text = f"({self.position(self.or_file)}/{self.maxentry}) {basename(self.or_file)} (" + _("changed") + ")"
			elif name.startswith("/tmp/changed2"):
				text_name = text_name + " (" + _("auto rotated") + ")"
				text = number + text_name
			currPic = [text, self.index, ptr, rt, "pic", typ[1:], text_name, pure_name, self.load_file, self.exif]
		self.broken = 0
		if self.erststart == 0 or not self.currPic:
			self.currPic = currPic
			self.shownow = True
			self.ShowPicture()
			self.next()
			self.start_decode()
		else:
			self.currPic3 = currPic

	def load_failed(self):  # skip a broken picture in the direction of the last key
		self.broken += 1
		self.index = (self.index + self.step) % (self.maxentry + 1)
		self.start_decode()

	def load_timeout(self):
		self.maxTimer.stop()
		self.load = False
		self.pic_fertig = 1
		self.load_pic = None
		if self.filelist:
			self.load_failed()

	def load_new(self):
		if not self.currPic3:
			self.next()
			self.start_decode()

	def ShowPicture2(self):
		self.slideTimer.stop()
		if self.lastindex is not None and self.maxentry > 0:
			if self.lastindex == self.maxentry:
				loop_art = loop3.value if self.art == "random" else loop2.value
				if loop_art == "stop":
					self.Slide_stop()
					return
				if loop_art == "exit":
					self.eExit(None)
					return
			if not self.currPic3:
				if self.pic_fertig == 1:
					self.load_new()
				self.slideTimer.start(100)
			else:
				self.shownow = True
				self.currPic = self.currPic3
				self.currPic3 = None
				self.akt_index = self.currPic[1]
				if slideeffekt.value and self.currPic[4] == "pic":
					self.slide_start()
				else:
					self.ShowPicture()
				self.next()
				self.start_decode()

	def slide_start(self):  # the new picture moves over the old one
		pos = self["pic"].instance.position()
		size = self["pic"].instance.size()
		(x, y) = ((-1, -1), (1, -1), (0, -1), (1, 0), (0, 1), (-1, 0), (1, 1), (-1, 1))[randint(0, 7)]
		self.slide_pos = (pos.x(), pos.y())
		self.slide_way = (x * getDesktop(0).size().width(), y * getDesktop(0).size().height())
		self.slide_duration = {1: 3.0, 2: 1.5}.get(int(slideeffekt.value), 0.75)
		self.slide_begin = monotonic()
		self.movie_end()
		if bgcolor.value not in ("skin", "transparent"):
			self["bgr2"].show()
		self.set_text(self.currPic[0])
		self["pic2"].resize(eSize(size.width(), size.height()))
		self["pic2"].instance.setPixmap(self.currPic[2])
		self.movePic()
		self["pic2"].show()
		desktop = getDesktop(0).size()
		self.moveTimer.start(max(20, 20 * desktop.width() * desktop.height() // (1280 * 720)))  # faster steps pile up in the graphics queue

	def movePic(self):
		rest = 1 - (monotonic() - self.slide_begin) / self.slide_duration
		if rest > 0:
			self["pic2"].move(ePoint(self.slide_pos[0] + int(self.slide_way[0] * rest), self.slide_pos[1] + int(self.slide_way[1] * rest)))
		else:
			self.slide_finish()

	def slide_finish(self):
		if self.moveTimer.isActive():
			self.moveTimer.stop()
			self["pic2"].move(ePoint(self.slide_pos[0], self.slide_pos[1]))
			self.ShowPicture()

	def next_from_mov(self):
		if self.move == 1:
			self.ShowPicture2()

	def start_decode(self):
		if self.pic_fertig != 1 or not self.filelist:
			return
		while self.broken <= self.maxentry:
			pic = self.filelist[self.index][0]
			if exists(pic):
				break
			self.broken += 1
			self.index = (self.index + self.step) % (self.maxentry + 1)
		else:
			return
		self.load = True
		self.pic_fertig = 0
		self.load_file = pic
		self.exif = None
		self.maxTimer.start(self.maxtime * 1000)
		if pic.lower().endswith(TYPE_MOV):
			self.load_pic = pic
			self.finish_decode(pic)
			return
		try:
			self.exif = read_exif(pic)
			if a_rotate.value and not pic.startswith("/tmp/changed"):
				with Image.open(pic) as img:
					if self.exif:
						dreh = {3: 180, 6: 270, 8: 90}.get(self.exif.get("Orientation"))
					else:
						info = self.picload.getInfo(pic)
						dreh = {"Bottom-Right": 180, "Left-Bottom": 270, "Right-Top": 90}.get(str(info[7])) if info and len(info) > 7 else None
					if dreh:
						pic = f"/tmp/changed2{splitext(pic)[1]}"
						img.rotate(dreh, expand=True).save(pic)
		except (OSError, ValueError, SyntaxError) as err:  # let ePicLoad try the original
			print(f"[{MODULE_NAME}] {self.load_file}: {err}")
			pic = self.load_file
		self.load_pic = pic
		self.picload.startDecode(pic)

	def next(self):
		self.step = 1
		self.index = self.akt_index + 1
		if self.index > self.maxentry:
			if self.art == "random" and self.rotate_index is None:
				shuffle(self.filelist)
			self.index = 0

	def prev(self):
		self.step = -1
		self.index = self.akt_index - 1
		if self.index < 0:
			self.index = self.maxentry

	def PlayPause(self):
		if self.move == 1:
			self.playpauseService()
		else:
			if self.slideshow == 1 and self.pause == 0:
				self.pause = 1
				self.slide_finish()
				self.slideTimer.stop()
				self["play_icon"].instance.setPixmapFromFile(self.pause_icon)
				self["play_icon"].show()
				self.symbols_on = True
			else:
				self.Pause_end()
			self.selectionChanged()

	def Pause_end(self):
		if self.maxentry > 0:
			if self.move == 1:
				self.playpauseService()
			else:
				if self.symbols_on:
					self["play_icon"].instance.setPixmapFromFile(self.icon)
					self["play_icon"].show()
					if int(self.symbol_hide):
						self.symb_hideTimer.start(int(self.symbol_hide) * 1000)
				self.slideshow = 1
				self.pause = 0
				if self.zoom_on == 1:
					self.zoom_out()
				if self.rotate_index is not None:
					self.clear_rotate(3)
				else:
					self.slideTimer.startLongTimer(2)
				self.selectionChanged()

	def Slide_stop(self):
		self.slideshow = 0
		self.slide_finish()
		self.slideTimer.stop()
		self.movie_end()
		self["pic"].show()
		self["pic2"].hide()
		self["playline"].hide()
		if bgcolor.value not in ("skin", "transparent"):
			self["bgr2"].show()
		self["play_icon"].hide()

	def prevPic(self):
		self.slide_finish()
		if self.load is False:
			if self.zoom_on == 1:
				self.zoom_links()
			else:
				if self.move == 0 and self.slideshow == 1 and self.pause == 0:
					self.PlayPause()
				if self.rotate_index is not None:
					self.clear_rotate(1)
				else:
					self.prev()
					self.show_index(self.index)

	def nextPic(self):
		self.slide_finish()
		if self.zoom_on == 1:
			self.zoom_rechts()
		elif self.rotate_index is not None:
			self.clear_rotate(2)
		else:
			self.slideTimer.stop()
			if self.slideshow == 1 and self.pause == 0:
				self.ShowPicture2()
			else:
				self.next()
				self.show_index(self.index)

	def Pic_tools(self):
		if not self.akt_file:
			return
		self.resume = False  # go on after the menu
		if self.move == 1:
			if self.v_pause == 0:
				self.playpauseService()
				self.resume = True
		elif self.slideshow == 1 and self.pause == 0:
			self.PlayPause()
			self.resume = True
		pic, changed = (self.akt_file, "") if self.rotate_index is None else (self.or_file, self.akt_file)
		self.session.openWithCallback(self.Pic_tools_back, PictureCenterFS7_Filemenu, pic, changed, 2 if self.move == 1 else 1, list_func.value and not self.markerfile)

	def Pic_tools_resume(self):
		if self.resume:
			self.resume = False
			if self.move == 1:
				if self.v_pause == 1:
					self.playpauseService()
			else:
				self.Pause_end()

	def Pic_tools_back(self, edit=None):
		if isinstance(edit, str):
			self.Pic_tools_action(edit)
			return
		if self.rotate_index is not None and edit:
			self.clear_rotate(3)
		elif edit:
			old = [x[0] for x in self.filelist]
			if not exists(self.akt_file):  # deleted or moved
				if self.markerfile:
					read_marks(self.path, None, self.akt_file)
				self.filelist = [x for x in self.filelist if x[0] != self.akt_file]
			if not self.with_list and not self.markerfile:
				add_list = [x for x in list_pictures(self.path) if x[0] not in old]
				self.filelist[self.akt_index + 1:self.akt_index + 1] = add_list
			self.maxentry = len(self.filelist) - 1
			if not self.filelist:
				self.Exit()
				return
			if not exists(self.akt_file):
				if self.resume:
					self.pause = 0
					self.resume = False
				self.step = 1
				self.show_index(self.akt_index)
				return
			self.currPic3 = None
			self.next()
			self.start_decode()
		self.Pic_tools_resume()

	def Pic_tools_action(self, key):  # a key chosen in the menu
		if key in ("red", "yellow", "record", "nextBouquet", "prevBouquet"):
			{"red": self.text, "yellow": self.toggle_art, "record": self.mark_list, "nextBouquet": self.faster, "prevBouquet": self.slower}[key]()
			self.Pic_tools_resume()
		elif key == "green":
			if not self.resume:  # else it is paused already
				self.PlayPause()
		elif key == "right":
			if self.move == 0:
				self.Pic_tools_resume()
			self.nextPic()
		else:
			{
				"cancel": self.Exit, "info": self.StartExif, "blue": self.blue, "ok": self.KeyOk, "up": self.zoom_up, "down": self.zoom_down,
				"Back": self.zoomfenster_minus, "For": self.zoomfenster_plus, "9": self.rotat_rechts, "7": self.rotat_links,
				"4": self.FLIP_TOP_BOTTOM, "2": self.FLIP_LEFT_RIGHT, "5": self.manipulation_exit, "left": self.prevPic, "stop": self.Slide_stop
			}[key]()

	def StartExif(self):
		if not self.akt_file:
			return
		if self.move == 1:
			show_exif(self.session, self.akt_file, None)
			return
		if self.slideTimer.isActive() or self.moveTimer.isActive():
			self.PlayPause()
		file = self.akt_file if self.rotate_index is None else self.or_file
		show_exif(self.session, file, self.currPic[9] or self.picload.getInfo(file))

	def faster(self):
		if self.slidetime > 2:
			self.slidetime = self.slidetime - 1
			self.slidetime_msg()

	def slower(self):
		self.slidetime = self.slidetime + 1
		self.slidetime_msg()

	def slidetime_msg(self):
		sl_text = _("Slide Time has been changed to") + " " + str(self.slidetime) + " " + _("seconds")
		self.session.open(MessageBox, sl_text, MessageBox.TYPE_INFO, timeout=3, close_on_any_key=True)

	def toggle_art(self):
		if self.rotate_index is not None or not self.filelist:
			return
		if self.art == "random":
			self.filelist.sort(key=lambda x: "".join(x[1]).lower())
			self.art = "all"
			self.icon = self.play_icon
		else:
			self.art = "random"
			shuffle(self.filelist)
			self.icon = self.random_icon
		self.akt_index = self.lastindex = self.position(self.akt_file)
		self.currPic3 = None  # another picture is the next one now
		self.next()
		self.start_decode()
		if self.symbols_on:
			self["play_icon"].hide()
			self["play_icon"].instance.setPixmapFromFile(self.icon)
			self["play_icon"].show()
			if self.symbol_hide > 0:
				self.symb_hideTimer.start(int(self.symbol_hide) * 1000)

	def text(self):
		size_w = self.instance.size().width()
		size_h = self.instance.size().height()
		if self.txt is not True:
			self.txt = True
			zeil = self.zeil_size
			self["txt_zeile"].show()
			if z1_bgcolor.value != "transparent":
				self["backline"].show()
		else:
			self.txt = False
			zeil = 0
			self["txt_zeile"].hide()
			self["backline"].hide()

		self["pic"].resize(eSize(size_w - (framesize.value * 2), size_h - zeil - (framesize.value * 2)))
		self["pic"].move(ePoint(framesize.value, framesize.value + zeil))
		self.picload.setPara([self["pic"].instance.size().width(), self["pic"].instance.size().height(), 1, 1, False, 1, self.bgcolor])
		if self.move == 0:
			self.show_index(self.akt_index)  # again in the new size
		else:
			self.currPic3 = None
			self.next()
			self.start_decode()

	def manipulation_exit(self):
		if self.zoom_on == 1:
			self.zoom_out()
		if self.rotate_index is not None:
			self.clear_rotate(3)

	def playpauseService(self):
		if self.move == 1:
			service = self.session.nav.getCurrentService()
			if service:
				servicePause = service.pause()
				if servicePause is not None:
					if self.v_pause == 0:
						self.v_pause = 1
						servicePause.pause()
						self["play_icon"].instance.setPixmapFromFile(self.pause_icon)
					else:
						self.v_pause = 0
						self["play_icon"].instance.setPixmapFromFile(self.icon)
						if self.symbols_on and self.symbol_hide > 0:
							self.symb_hideTimer.start(int(self.symbol_hide) * 1000)
						servicePause.unpause()
					self.selectionChanged()

	def lockShow(self):
		pass

	def unlockShow(self):
		pass

	def stopTimers(self):
		for timer in (self.slideTimer, self.moveTimer, self.maxTimer, self.symb_hideTimer):
			timer.stop()
		self.load_pic = None  # a picture that is still loading is ignored

	def eExit(self, ref=None):
		self.stopTimers()
		if self.move == 1:
			self.session.nav.playService(self.altservice)
		self.close(ref)

	def Exit(self):
		if self.filelist and (self.zoom_on == 1 or self.rotate_index is not None):
			self.manipulation_exit()
			return
		self.stopTimers()
		for name in (f"/tmp/changed.{self.source_typ}", f"/tmp/changed2.{self.source_typ}"):
			if exists(name):
				remove(name)
		if not self.saver:
			parser = read_data()
			parser.remove_section("last_path")
			parser.add_section("last_path")
			for name, value in (("path", self.path), ("read_sub", vollbildsets[3]), ("sortierung", vollbildsets[0]), ("infoline", vollbildsets[1]), ("videoplay", vollbildsets[2]), ("index", 0 if self.art == "random" else self.akt_index), ("file", self.akt_file)):
				parser.set("last_path", name, str(value))
			write_data(parser)
		if self.move == 1:
			self.session.nav.playService(self.altservice)
		self.close(None)


class pcFSLCDScreen(Screen):
	def __init__(self, session, parent):
		self.skin = load_skin("display", "")
		Screen.__init__(self, session, parent=parent)
		self.skinName = "pcFSLCDScreen"
		self["title"] = Label("PictureCenterFS")
		self["plays"] = Label("")
		self["index"] = Label("")
		self["anzahl"] = Label("")
		self["name1"] = Label("")
		self.onShow.append(self.addWatcher)
		self.onHide.append(self.removeWatcher)

	def addWatcher(self):
		self.parent.onChangedEntry.append(self.selectionChanged)
		self.parent.selectionChanged()

	def removeWatcher(self):
		self.parent.onChangedEntry.remove(self.selectionChanged)

	def selectionChanged(self, play, gesamt, nummer, name1):
		self["plays"].setText(play)
		self["index"].setText(nummer)
		self["anzahl"].setText(gesamt)
		self["name1"].setText(name1)
