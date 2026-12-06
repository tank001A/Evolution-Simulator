# ucs_mpa is the uniaxial compressive strength
# weathering_factor multiplies the weathering speed, so higher weathers faster
# ph_buffering is how well the rock resists the soil becoming acidic
# (assumed values, limestone is highest)

ROCK_PROPERTIES = {
    "granite": {
        "ucs_mpa": 175.0,
        "weathering_factor": 0.8,
        "ph_buffering": 0.4
    },
    "basalt": {
        "ucs_mpa": 200.0,
        "weathering_factor": 0.7,
        "ph_buffering": 0.8
    },
    "sandstone": {
        "ucs_mpa": 80.0,
        "weathering_factor": 1.2,
        "ph_buffering": 0.5
    },
    "limestone": {
        "ucs_mpa": 100.0,
        "weathering_factor": 1.3,
        "ph_buffering": 2.0
    },
    "shale": {
        "ucs_mpa": 50.0,
        "weathering_factor": 1.8,
        "ph_buffering": 1.0
    }
}