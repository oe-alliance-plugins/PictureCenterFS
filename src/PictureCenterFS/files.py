# PYTHON IMPORTS
from os import remove
from os.path import basename, dirname, exists, getsize, isdir, join, splitext
from shlex import quote
from shutil import copyfile

# ENIGMA IMPORTS
from enigma import ePicLoad, getDesktop
from Components.ActionMap import NumberActionMap
from Components.Pixmap import Pixmap
from Components.Sources.List import List
from Screens.Console import Console
from Screens.LocationBox import LocationBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.Directories import SCOPE_CURRENT_SKIN, SCOPE_PLUGINS, resolveFilename
from Tools.LoadPixmap import LoadPixmap

# PLUGIN IMPORTS
from . import DATAPATH, _  # for localized messages

PLUGINNAME = "PictureCenterFS"
TYPE_MOV = (".mpg", ".mov", ".mp4", ".mkv", ".avi", ".mpeg", ".mts", ".m2ts", ".wmv", ".flv")
SKINPATH = resolveFilename(SCOPE_PLUGINS, "Extensions/PictureCenterFS/skin/")
MARKFILE = "/tmp/pcfs_mark"


def skin_folder():
	return "fHD" if getDesktop(0).size().width() > 1850 else "HD"


def load_skin(name, folder=None):  # read when a screen is opened: the resolution can change without a restart
	with open(join(SKINPATH, skin_folder() if folder is None else folder, f"{name}.xml"), encoding="utf-8") as file:
		return file.read()


class PictureCenterFS7_Filemenu(Screen):
	def __init__(self, session, file1, file2="", akti=None, marks=False):  # akti: opened from the full screen, 1 = picture, 2 = movie
		self.skin = load_skin("pcFS_menulist")
		self.file1 = file1
		self.file2 = file2
		self.edit = 0
		Screen.__init__(self, session)
		self.skinName = "PictureCenterFS7_Filemenu"
		mlist = []
		template = "default"
		pics = [None] + [self.keyPixmap(str(i)) for i in range(1, 4)]
		nums = ["", "1 ", "2 ", "3 "]
		if all(pics[1:]):
			template = "with_numpic"
			nums = [""] * 4
		mlist.append((nums[1] + _("Copy selected/displayed file"), "copy", pics[1]))
		if len(self.file2) > 0:
			mlist.append((nums[2] + _("save changes in the original image"), "save_rotat", pics[2]))
		else:
			mlist.append((nums[2] + _("Move selected/displayed file"), "move", pics[2]))
			mlist.append((nums[3] + _("Delete selected/displayed file"), "delete", pics[3]))
		self.numbers = len(mlist)
		if akti:
			mlist.append((" ", "", None))
			for text, action, key in self.keyList(akti, marks):
				pic = self.keyPixmap(key) if template == "with_numpic" else None
				mlist.append((text if pic else f"{text}  [{key.upper()}]", action, pic))
		self.m_liste = mlist
		self["m_liste"] = List([])
		self["m_liste"].style = template
		self["thumb"] = Pixmap()
		self.picload = ePicLoad()
		self.picload.PictureData.get().append(self.showPic)
		self.setTitle(PLUGINNAME + ": " + (_("Options for edited image") if self.file2 else _("Options for selected/displayed file")))
		self["actions"] = NumberActionMap(["OkCancelActions", "ColorActions", "InputActions", "DirectionActions"],
		{
				"ok": self.run,
				"cancel": self.exit,
				"1": self.keyNumberGlobal,
				"2": self.keyNumberGlobal,
				"3": self.keyNumberGlobal,
		}, -1)
		self.onLayoutFinish.append(self.showActions)  # openATV scales only lists that are filled after the layout.
		self.onLayoutFinish.append(self.show_pic)

	def showActions(self):
		self["m_liste"].setList(self.m_liste)

	def keyPixmap(self, key):
		for name in (f"skin_default/buttons/key_{key}.png", f"skin_default/buttons/{key}.png", f"buttons/key_{key}.png"):
			path = resolveFilename(SCOPE_CURRENT_SKIN, name)
			if exists(path):
				return LoadPixmap(path)
		return None

	def keyList(self, akti, marks):  # the keys of the full screen: text, returned action, name on the remote control
		keys = [
			(_("Back to Startscreen"), "cancel", "exit"),
			(_("Show/Hide Text"), "red", "red"),
			(_("Pause / Resume Slideshow"), "green", "green"),
			(_("toggle Slideshow random/sorted"), "yellow", "yellow")
		]
		if akti == 1:
			keys += [
				(_("Show Exif-Data"), "info", "info"),
				(_("Zoom"), "blue", "blue"),
				(_("Start Zoom"), "ok", "ok"),
				(_("Zoom range Up"), "up", "up"),
				(_("Zoom range Down"), "down", "down"),
				(_("Decrease zoom range"), "Back", "rewind"),
				(_("Increase zoom range"), "For", "forward"),
				(_("Rotate 90->"), "9", "9"),
				(_("Rotate <-90"), "7", "7"),
				(_("Flip image horizontally"), "4", "4"),
				(_("Flip image vertically"), "2", "2"),
				(_("Undo image changes"), "5", "5")
			]
		keys += [
			(_("Next Picture or zoom range right"), "right", "right"),
			(_("Prev. Picture or zoom range left"), "left", "left"),
			(_("Stop Slideshow"), "stop", "stop")
		]
		if marks:
			keys.append((_("Add to marked list"), "record", "rec"))
		keys += [(_("Slide-time faster"), "nextBouquet", "bouquet+"), (_("Slide-time slower"), "prevBouquet", "bouquet-")]
		return keys

	def show_pic(self):
		size = self["thumb"].instance.size()
		self.picload.setPara((size.width(), size.height(), 1, 1, False, 1, "#000000"))
		pic = self.file2 or self.file1
		if pic.lower().endswith(TYPE_MOV):
			pic = f"{SKINPATH}pictures/mov.jpg"
		self.picload.startDecode(pic)

	def showPic(self, picInfo=""):
		ptr = self.picload.getData()
		if ptr is not None:
			self["thumb"].instance.setPixmap(ptr)

	def keyNumberGlobal(self, number):
		if number <= self.numbers:
			self["m_liste"].setIndex(number - 1)
			self.run()

	def run(self):
		ind = self["m_liste"].getIndex()
		returnValue = self.m_liste[ind][1]
		if returnValue == 'delete':
			self.del_file()
		elif returnValue == 'copy':
			self.copy()
		elif returnValue == 'move':
			self.move()
		elif returnValue == 'save_rotat':
			self.save_rotat()
		elif returnValue:
			self.close(returnValue)

	def save_rotat(self):
		self.session.openWithCallback(self.save_rotat2, MessageBox, _("Selected file:") + "\n" + self.file1 + "\n\n" + _("Do you really want to overwrite this file?"), MessageBox.TYPE_YESNO, default=False)

	def save_rotat2(self, args=None):
		if args:
			try:
				copyfile(self.file2, self.file1)
				self.session.openWithCallback(self.exit, MessageBox, (self.file1 + "\n" + _("file successfully saved")), MessageBox.TYPE_INFO)
			except OSError as err:
				txt = f"OS-Error:\n{err}"
				self.session.openWithCallback(self.exit, MessageBox, txt, MessageBox.TYPE_INFO)

	def copy(self):
		if len(self.file2) <= 0:
			self.file2 = self.file1
		text1, self.endung = splitext(basename(self.file1))
		self.session.openWithCallback(self.copy2, VirtualKeyBoard, title=_("Edit file-save-name:"), text=text1)

	def copy2(self, filename):
		if filename:
			self.oldpath = f"{dirname(self.file1)}/"
			self.filename = f"{filename}{self.endung}"
		else:
			self.filename = basename(self.file1)
		self.session.openWithCallback(self.callCopy, BackupLocationBox, _("Please select target path..."), join(dirname(dirname(self.file1)), ""), self.minFree())

	def minFree(self):  # LocationBox wants MB
		return getsize(self.file1) / 1000000 if exists(self.file1) else None

	def callCopy(self, path):
		if path is not None:
			self.copy_source = self.file2
			self.copy_target = f"{path}{self.filename}"
			if exists(f"{path}{self.filename}"):
				self.session.openWithCallback(self.callCopy2, MessageBox, _("The file already exists in this path, overwrite?"), MessageBox.TYPE_YESNO)
			else:
				self.callCopy2(1)

	def callCopy2(self, answer):
		if answer:
			try:
				copyfile(self.copy_source, self.copy_target)
				self.session.openWithCallback(self.exit, MessageBox, (self.file1 + "\n" + _("File successfully copied to") + "\n" + self.copy_target), MessageBox.TYPE_INFO)
			except OSError as err:
				txt = f"OS-Error:\n{err}"
				self.session.openWithCallback(self.exit, MessageBox, txt, MessageBox.TYPE_INFO)

	def move(self):
		self.session.openWithCallback(self.callmove, BackupLocationBox, _("Please select target path..."), f"{dirname(self.file1)}/", self.minFree())

	def del_file(self):
		self.session.openWithCallback(self.del_file_ok, MessageBox, _("Selected file:") + "\n" + self.file1 + "\n\n" + _("Do you really want to delete this file?"), MessageBox.TYPE_YESNO, default=False)

	def del_file_ok(self, answer):
		if answer:
			try:
				remove(self.file1)
				self.edit = 1
				self.session.openWithCallback(self.exit, MessageBox, (self.file1 + "\n" + _("file is deleted")), MessageBox.TYPE_INFO)
			except OSError as err:
				txt = f"OS-Error:\n{err}"
				self.session.openWithCallback(self.exit, MessageBox, txt, MessageBox.TYPE_INFO)

	def callmove(self, path):
		if path is not None:
			source = self.file1
			target = f"{path}{basename(self.file1)}"
			if exists(target):
				self.session.open(MessageBox, _("The file already exists in this path") + "\n" + target, MessageBox.TYPE_ERROR, timeout=5)
				return
			try:
				copyfile(source, target)  # an error keeps the original
				remove(source)
				self.edit = 1
				self.session.openWithCallback(self.exit, MessageBox, (self.file1 + "\n" + _("file successfully moved")), MessageBox.TYPE_INFO)
			except OSError as err:
				txt = f"OS-Error:\n{err}"
				self.session.openWithCallback(self.exit, MessageBox, txt, MessageBox.TYPE_INFO)

	def exit(self, args=None):
		if args or self.edit:
			self.close(1)
		else:
			self.close()


def save_mark(session, name):
	try:
		copyfile(MARKFILE, join(DATAPATH, name))
	except OSError as err:
		session.open(MessageBox, f"OS-Error:\n{err}", MessageBox.TYPE_ERROR, timeout=5)


class backup:
	NAME = "ConfFS_backup.tar.gz"

	def __init__(self, session):
		self.session = session
		self.file = ""

	def backup(self):
		self.session.openWithCallback(self.callBackup, BackupLocationBox, _("Please select the backup path..."))

	def callBackup(self, path):
		if path is None:
			self.err(_("Backup failed"))
		elif not isdir(path):
			self.err(_("Directory %s nonexistent.") % path)
		else:
			self.file = join(path, self.NAME)
			if exists(self.file):
				self.session.openWithCallback(self.runBackup, MessageBox, _("Overwrite existing Backup?"), type=MessageBox.TYPE_YESNO)
			else:
				self.runBackup(True)

	def runBackup(self, answer):
		if answer:
			self.session.open(Console, _("Backup Settings..."), [f"tar czvf {quote(self.file)} -C / {quote(DATAPATH.strip('/'))}"])

	def restore(self):
		self.session.openWithCallback(self.callRestore, BackupLocationBox, _("Please select the restore path..."))

	def callRestore(self, path):
		if path is None:
			self.err(_("restore failed"))
			return
		self.file = join(path, self.NAME)
		if exists(self.file):
			self.session.openWithCallback(self.runRestore, MessageBox, _("Overwrite existing Files?"), type=MessageBox.TYPE_YESNO)
		else:
			self.err(_("File %s nonexistent.") % self.file)

	def runRestore(self, answer):
		if answer:
			self.session.open(Console, _("Restore Settings..."), [f"tar xzvf {quote(self.file)} -C /"])

	def err(self, text):
		self.session.open(MessageBox, text, type=MessageBox.TYPE_ERROR, timeout=5)


class BackupLocationBox(LocationBox):
	def __init__(self, session, text, dir=None, minFree=None):
		inhibitDirs = ["/bin", "/boot", "/dev", "/lib", "/proc", "/sbin", "/sys", "/usr", "/var"]
		if not dir or not isdir(dir):
			dir = "/"
		LocationBox.__init__(self, session, text=text, currDir=dir, inhibitDirs=inhibitDirs, minFree=minFree)
		self.skinName = "LocationBox"
