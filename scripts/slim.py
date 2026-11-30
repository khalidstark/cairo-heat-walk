import numpy as np, glob
for f in glob.glob("../data/raw/scenes/*.npz"):
    z=np.load(f)
    if z["ndvi"].size>1 or z["lst"].dtype!=np.float16:
        d=dict(lst=z["lst"],dt=z["dt"],cc=z["cc"],ndvi=np.zeros(1,"f2"),ndbi=np.zeros(1,"f2")); z.close(); np.savez_compressed(f,**d)
