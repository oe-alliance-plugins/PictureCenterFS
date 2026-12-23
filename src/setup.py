from re import search
from setuptools import setup
import setup_translate

pkg = 'Extensions.PictureCenterFS'
with open('PictureCenterFS/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

setup(name='enigma2-plugin-extensions-picturecenterfs',
       version=version,
       description="Show pictures and videos from the receiver or the network on the TV.",
       package_dir={pkg: 'PictureCenterFS'},
       packages=[pkg],
       package_data={pkg: ['skin/pictures/*.png', 'skin/pictures/*.jpg', 'skin/*.xml', 'skin/fHD/*.xml', 'skin/fHD/pictures/*.png', 'skin/HD/*.xml', 'skin/HD/pictures/*.png', '*.png', '*.xml', 'locale/*/LC_MESSAGES/*.mo', 'LICENSE', 'maintainer.info']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
