"""ASCII City — a browser-runnable ASCII city exploration game.

Prompts #1-#20:
  #1  Grid generator       #2  Building placement     #3  Street network
  #4  Character movement   #5  View window            #6  Elevation system
  #7  Lift/elevator        #8  Building interior      #9  Multi-building
  #10 Height map           #11 Park/lake              #12 Look-around mini-map
  #13 Coordinate display   #14 Z-level transition     #15 ASCII camera angles
  #16 Web server API       #17 Browser frontend       #18 Responsive rendering
  #19 State persistence    #20 Help overlay
"""
from .grid import CityGrid, CityTile, Terrain
from .buildings import Building, place_buildings
from .player import Player, Direction
from .renderer import Renderer
from .game import Game, GameState

__all__ = [
    "CityGrid", "CityTile", "Terrain",
    "Building", "place_buildings",
    "Player", "Direction",
    "Renderer",
    "Game", "GameState",
]
