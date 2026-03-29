# add_widget.py
from lib import WIDGET_ICONS, WIDGET_REGISTRY
from widgets.browser import WebBrowserWidget
from widgets.catgif import CatGif
from widgets.compass import CompassWidget
from widgets.engine_temp_widget import EngineTempWidget
from widgets.fuel_monitor import FuelMonitorWidget
from widgets.gif import Gif
from widgets.gmeter import GForceWidget
from widgets.graph_nav_data import NavDataWidgetGraph
from widgets.lap_timer_widget import LapTimerWidget
from widgets.navdata import NavDataWidget
from widgets.oscilloscope import OscilloscopeWidget
from widgets.particle_gravity import ParticleGravityWidget
from widgets.piano import PianoWidget
from widgets.robo import RoboEyeWidget
from widgets.speedometer import SpeedometerWidget
from widgets.tetris import TetrisWidget
from widgets.tyre_widget import TyreWidget
from widgets.tyre_widget_new import TyreWidgetNew
from widgets.widget_inside_widget import ContainerWidget

WIDGET_REGISTRY.update({
    GForceWidget.WIDGET_TYPE:    GForceWidget,
    SpeedometerWidget.WIDGET_TYPE: SpeedometerWidget,
    NavDataWidget.WIDGET_TYPE:   NavDataWidget,
    ContainerWidget.WIDGET_TYPE: ContainerWidget,
    TyreWidget.WIDGET_TYPE:      TyreWidget,
    TyreWidgetNew.WIDGET_TYPE:   TyreWidgetNew,
    LapTimerWidget.WIDGET_TYPE:  LapTimerWidget,
    EngineTempWidget.WIDGET_TYPE: EngineTempWidget,
    CompassWidget.WIDGET_TYPE:   CompassWidget,
    Gif.WIDGET_TYPE:   Gif,
    RoboEyeWidget.WIDGET_TYPE:   RoboEyeWidget,
    PianoWidget.WIDGET_TYPE:   PianoWidget,
    CatGif.WIDGET_TYPE:   CatGif,
    WebBrowserWidget.WIDGET_TYPE:   WebBrowserWidget,
    TetrisWidget.WIDGET_TYPE:   TetrisWidget,
    NavDataWidgetGraph.WIDGET_TYPE:   NavDataWidgetGraph,
    FuelMonitorWidget.WIDGET_TYPE:   FuelMonitorWidget,
    OscilloscopeWidget.WIDGET_TYPE:   OscilloscopeWidget,
    ParticleGravityWidget.WIDGET_TYPE:   ParticleGravityWidget,
})

WIDGET_ICONS.update({
    "Speedometer":    "⚡",
    "Nav Data":       "🧭",
    "Container":      "▦",
    "GForce":         "G",
    "Tyres":          "🔵",
    "Tacho":          "🔴",
    "Lap Timer":      "⏱",
    "Engine Temp":    "🌡",
    "Compass":        "🧭",
    "gif":        "G",
    "RoboEyeWidget":        "G",
    "PianoWidget":        "G",
    "CatGif":        "G",
    "WebBrowserWidget":        "G",
    "TetrisWidget":        "G",
    "NavDataWidgetGraph":        "G",
    "FuelMonitorWidget":        "G",
    "OscilloscopeWidget":        "G",
    "ParticleGravityWidget":        "G",
})

