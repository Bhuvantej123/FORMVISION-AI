from .analysis import bp as analysis
from .library import bp as library
from .live import bp as live
from .profiles import bp as profiles
from .system import bp as system
from .training import bp as training

ALL_BLUEPRINTS = (system, library, profiles, training, analysis, live)
