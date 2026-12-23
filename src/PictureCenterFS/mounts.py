# PYTHON IMPORTS
from os import close, makedirs, remove, rmdir, write
from os.path import exists, ismount, join
from shlex import quote
from tempfile import mkstemp
from xml.etree.ElementTree import ParseError, parse

# ENIGMA IMPORTS
from Components.Console import Console
from Components.Harddisk import harddiskmanager
from Tools.Directories import SCOPE_SYSETC, resolveFilename

AUTOMOUNTS = resolveFilename(SCOPE_SYSETC, "enigma2/automounts.xml")
AUTONETWORK = resolveFilename(SCOPE_SYSETC, "auto.network")
MOUNTPATH = "/media/net/"


def read_automounts():
	mounts = {}
	if exists(AUTOMOUNTS):
		try:
			root = parse(AUTOMOUNTS).getroot()
		except (OSError, ParseError) as err:
			print(f"[PictureCenterFS] {AUTOMOUNTS}: {err}")
			return mounts
		for kind, options in (("nfs", "rw,nolock,tcp"), ("cifs", "rw,nolock")):
			for mount in root.findall(f"{kind}/mount"):
				mounts[mount.findtext("sharename") or "MEDIA"] = {
					"type": kind,
					"active": mount.findtext("active") == "True",
					"ip": mount.findtext("ip") or "192.168.0.0",
					"dir": mount.findtext("sharedir") or "exports",
					"options": mount.findtext("options") or options,
					"username": mount.findtext("username") or "guest",
					"password": mount.findtext("password") or ""
				}
	return mounts


def read_autonetwork():
	mounts = {}
	if exists(AUTONETWORK):
		with open(AUTONETWORK, encoding="utf-8", errors="surrogateescape") as file:
			lines = [line.strip().split("\t", 2) for line in file]
		for line in lines:
			if len(line) == 3 and not line[0].startswith("*"):
				name, options, share = line
				options, _sep, password = options.partition(",pass=")
				options, _sep, username = options.partition(",user=")
				kind, _sep, options = options.partition("-fstype=")[2].partition(",")
				host, _sep, folder = share.lstrip(":/").replace("\\ ", " ").replace("\\$", "$").partition("/")
				if kind in ("nfs", "cifs") and host and folder:
					mounts[name.lstrip("#")] = {"type": kind, "active": not name.startswith("#"), "ip": host.rstrip(":"), "dir": folder, "options": options, "username": username or "guest", "password": password}
	return mounts


class AutoMount:
	"""Mounts the active shares of enigma2 and unmounts the others, callback is called when all is done."""

	def __init__(self, callback):
		self.callback = callback
		self.console = Console()
		self.optionFile = None
		self.mounts = list({**read_automounts(), **read_autonetwork()}.items())
		self.next()

	def next(self):
		while self.mounts:
			name, data = self.mounts.pop(0)
			path = join(MOUNTPATH, name)
			if data["active"] != ismount(path):
				print(f"[PictureCenterFS] {'mount' if data['active'] else 'umount'} {path}")
				self.console.ePopen(self.mountCommand(path, data) if data["active"] else f"umount -fl {quote(path)}", self.finished, (name, path))
				return
		self.callback()

	def mountCommand(self, path, data):
		makedirs(path, exist_ok=True)
		folder = data["dir"].strip("/")
		if data["type"] == "nfs":
			return f"mount -t nfs -o {quote('tcp,' + data['options'])} {quote(data['ip'] + ':/' + folder)} {quote(path)}"
		# The console writes every command to the log, the password must not be a part of it.
		handle, self.optionFile = mkstemp(prefix="pcfs")
		write(handle, f"{data['options']},iocharset=utf8,rsize=8192,wsize=8192,username={data['username']},password={data['password']}".encode(errors="surrogateescape"))
		close(handle)
		return f"mount -t cifs -o \"$(cat {self.optionFile})\" {quote('//' + data['ip'] + '/' + folder)} {quote(path)}"

	def finished(self, result, retval, extra_args):
		name, path = extra_args
		if self.optionFile:
			remove(self.optionFile)
			self.optionFile = None
		if retval:
			print(f"[PictureCenterFS] {path}: {result}")
		if ismount(path):
			harddiskmanager.addMountedPartition(path, name)
		else:
			harddiskmanager.removeMountedPartition(path)
			try:
				rmdir(path)  # only an empty directory
			except OSError:
				pass
		self.next()
