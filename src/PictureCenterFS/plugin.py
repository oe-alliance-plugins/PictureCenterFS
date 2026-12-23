#####################################
#      PictureCenterFS for VU+      #
#                                   #
#          Enigma2 Plugin           #
#                                   #
#  Coded by shadowrider (c)2011     #
#  Py3-Version: Mr.Servo @openA.TV  #
#####################################

# PYTHON IMPORTS
from configparser import ConfigParser, Error

# ENIGMA IMPORTS
from Components.config import ConfigSelection, ConfigSubsection, config
from Plugins.Plugin import PluginDescriptor

# PLUGIN IMPORTS
from . import DATAFILE, _  # for localized messages

# This file is loaded at every start of the receiver, the screens in ui.py only when they are opened.
config.plugins.PictureCenterFS = ConfigSubsection()
config.plugins.PictureCenterFS.hauptmenu = ConfigSelection(default="1", choices=[("1", _("Menu")), ("2", _("Menu & Mainmenu")), ("3", _("Menu & Extensionsmenu")), ("4", _("Menu, Mainmenu & Extensionsmenu"))])


def saver_active():
	parser = ConfigParser(interpolation=None)
	try:
		parser.read(DATAFILE, encoding="utf-8")
	except (Error, UnicodeDecodeError):
		return True
	return parser.get("settings", "saver_on", fallback="True").strip() == "True"


def main(session, **kwargs):
	from .ui import PictureCenterFS7, load_settings
	load_settings()  # the file can come from a backup
	session.open(PictureCenterFS7)


def menu(menuid, **kwargs):
	if menuid == "mainmenu":
		return [("PictureCenterFS", main, "pcfs", 66)]
	return []


def screensaver(session, **kwargs):
	from .ui import Pic_Full_View3, load_settings, saver_on, saver_path
	load_settings()
	if saver_on.value and saver_path.value:
		session.open(Pic_Full_View3, saver_path.value, "saver")


def Plugins(**kwargs):
	text = _("View your pictures comfortably and more")
	icon = "PictureCenterFS.png"
	plist = [PluginDescriptor(name="PictureCenterFS", description=text, where=[PluginDescriptor.WHERE_PLUGINMENU], icon=icon, fnc=main)]
	if saver_active():
		plist.append(PluginDescriptor(name="Screensaver PCFS", description=_("Your pictures as screensaver"), where=[PluginDescriptor.WHERE_PLUGINMENU], icon=icon, fnc=screensaver))
	if config.plugins.PictureCenterFS.hauptmenu.value in ("3", "4"):
		plist.append(PluginDescriptor(name="PictureCenterFS", description=text, icon=icon, where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=main))
	if config.plugins.PictureCenterFS.hauptmenu.value in ("2", "4"):
		plist.append(PluginDescriptor(name="PictureCenterFS", icon=icon, where=PluginDescriptor.WHERE_MENU, fnc=menu))
	return plist
