from glob import glob
from setuptools import setup

paquete = "mision_levantamiento"
setup(
    name=paquete,
    version="0.2.0",
    packages=[paquete],
    data_files=[("share/ament_index/resource_index/packages", ["resource/" + paquete]),
                ("share/" + paquete, ["package.xml"]),
                ("share/" + paquete + "/launch", glob("launch/*.launch.py"))],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Jairo Olguín Roque",
    description="Misión de levantamiento en serpentín con filtro CBF (PX4 + MAVROS)",
    license="MIT",
    entry_points={"console_scripts": ["mision = mision_levantamiento.nodo_mision:main",
                                      "reloj_gz = mision_levantamiento.reloj_gz:main"]},
)
