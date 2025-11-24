import streamlit as st
import folium
from folium.plugins import Draw
from streamlit_folium import st_folium
import numpy as np
import time
from spatial_structures import QuadTree, KDTree, RTree

st.set_page_config(layout="wide", page_title="GeoIndex Explorer")

st.title("Análisis Comparativo de Índices Espaciales")
st.markdown("""
1. Usa el **Cuadrado** para dibujar.
2. **Polígono:** Búsqueda irregular avanzada.
""")

if 'query_state' not in st.session_state:
    st.session_state.query_state = {
        'found_ids': [], 'visited': 0, 'time': 0, 
        'last_geometry': None,
        'has_run': False,
        'geo_type': 'rect' 
    }

def clear_search():
    st.session_state.query_state['has_run'] = False
    st.session_state.query_state['last_geometry'] = None

# --- Sidebar ---
st.sidebar.header("Configuración")
structure_type = st.sidebar.radio("Seleccione la estructura", ["Quadtree", "KD-Tree", "R-Tree"], on_change=clear_search)

n_points = st.sidebar.slider("Cantidad de Puntos", 50, 1000, 300, on_change=clear_search)
capacity = st.sidebar.slider("Capacidad del Nodo", 2, 20, 5, on_change=clear_search)
data_dist = st.sidebar.selectbox("Distribución", ["Aleatoria Uniforme", "Clúster (Ciudad)", "Diagonal"], on_change=clear_search)

CENTER_LAT, CENTER_LON = 6.2442, -75.5812
WIDTH, HEIGHT = 0.06, 0.06

@st.cache_data
def get_dataset(n, dist):
    data = []
    lats, lons = [], []
    if dist == "Aleatoria Uniforme":
        lats = np.random.uniform(CENTER_LAT - HEIGHT/2, CENTER_LAT + HEIGHT/2, n)
        lons = np.random.uniform(CENTER_LON - WIDTH/2, CENTER_LON + WIDTH/2, n)
    elif dist == "Clúster (Ciudad)":
        lats = np.random.normal(CENTER_LAT, HEIGHT/5, n)
        lons = np.random.normal(CENTER_LON, WIDTH/5, n)
    elif dist == "Diagonal":
        base = np.linspace(CENTER_LAT - HEIGHT/2, CENTER_LAT + HEIGHT/2, n)
        lats = base + np.random.normal(0, HEIGHT/20, n)
        lons = (base - CENTER_LAT)/HEIGHT * WIDTH + CENTER_LON + np.random.normal(0, WIDTH/20, n)
    for i, (lat, lon) in enumerate(zip(lats, lons)):
        data.append({'coords': (lon, lat), 'id': i})
    return data

dataset = get_dataset(n_points, data_dist)

# --- Construcción ---
start_t = time.perf_counter()
tree = None

if structure_type == "Quadtree":
    boundary = {'x': CENTER_LON, 'y': CENTER_LAT, 'w': WIDTH * 1.5, 'h': HEIGHT * 1.5}
    tree = QuadTree(boundary, capacity)
    for p in dataset: tree.insert(p)
    rectangles = tree.get_all_rectangles()
elif structure_type == "KD-Tree":
    tree = KDTree(dataset, leaf_size=capacity)
    rectangles = tree.get_all_rectangles()
elif structure_type == "R-Tree":
    tree = RTree(capacity=capacity)
    for p in dataset: tree.insert(p)
    rectangles = tree.get_all_rectangles()

build_time = (time.perf_counter() - start_t) * 1000

# Métricas Avanzadas
total_nodes, max_depth, avg_fill = tree.calculate_stats()

# --- Mapa ---
col1, col2 = st.columns([3, 1])

with col1:
    m = folium.Map(location=[CENTER_LAT, CENTER_LON], zoom_start=13, tiles="CartoDB positron")

    # HERRAMIENTA DE DIBUJO: Ahora habilitamos POLÍGONOS
    draw = Draw(
        export=False, position='topleft',
        draw_options={
            'polyline': False, 'polygon': True, 'circle': False, 
            'marker': False, 'circlemarker': False, 'rectangle': True
        },
        edit_options={'edit': False}
    )
    draw.add_to(m)

    if structure_type == "Quadtree": color_edge = "blue"
    elif structure_type == "KD-Tree": color_edge = "purple"
    else: color_edge = "green"

    for rect in rectangles:
        if rect['is_leaf']:
            folium.Rectangle(
                bounds=rect['bounds'], color=color_edge, weight=1.5, fill=False, opacity=0.6,
                popup=f"Nivel {rect['depth']}"
            ).add_to(m)
        else:
             folium.Rectangle(
                bounds=rect['bounds'], color=color_edge, weight=0.5, fill=False, opacity=0.3,
                dash_array='5, 5'
            ).add_to(m)

    # DIBUJAR RESULTADOS
    if st.session_state.query_state['has_run']:
        found_ids = st.session_state.query_state['found_ids']
        # Puntos NO encontrados
        points_others = [p for p in dataset if p['id'] not in found_ids]
        for p in points_others:
            folium.CircleMarker([p['coords'][1], p['coords'][0]], radius=2, color="#cccccc", fill=True, fill_opacity=0.5).add_to(m)
        # Puntos ENCONTRADOS
        points_found = [p for p in dataset if p['id'] in found_ids]
        for p in points_found:
            folium.CircleMarker([p['coords'][1], p['coords'][0]], radius=5, color="red", fill=True, fill_opacity=1.0).add_to(m)
        
        # Dibujar la forma de búsqueda (Rectángulo o Polígono)
        last_geo = st.session_state.query_state['last_geometry']
        geo_type = st.session_state.query_state['geo_type']
        
        if last_geo:
            # Invertir coords para folium [Lat, Lon]
            folium_coords = [[c[1], c[0]] for c in last_geo]
            if geo_type == 'rect':
                # Si es rectangulo, solo necesitamos bounds min/max para dibujar la caja
                lats = [c[0] for c in folium_coords]
                lons = [c[1] for c in folium_coords]
                folium.Rectangle(bounds=[[min(lats), min(lons)], [max(lats), max(lons)]], color="red", weight=2, fill=False, dash_array='5, 5').add_to(m)
            else:
                # Polígono irregular
                folium.Polygon(locations=folium_coords, color="red", weight=2, fill=False, dash_array='5, 5').add_to(m)

    else:
        for p in dataset:
            folium.CircleMarker([p['coords'][1], p['coords'][0]], radius=3, color="#333333", fill=True, fill_opacity=0.6).add_to(m)

    output = st_folium(m, width="100%", height=600)

    if output and output['all_drawings']:
        last_draw = output['all_drawings'][-1]
        geometry_type = last_draw['geometry']['type'] # 'Polygon' para ambos, pero la herramienta difiere en la lista
        coords = last_draw['geometry']['coordinates'][0]
        
        # Detectar si es nuevo
        # Usamos coords como firma única
        current_signature = str(coords)
        last_signature = str(st.session_state.query_state['last_geometry'])
        
        if current_signature != last_signature:
            t0 = time.perf_counter()
            
            f_ids, visited = [], 0
            
            f_ids, visited = tree.query_polygon(coords)
            
            q_time = (time.perf_counter() - t0) * 1000
            
            st.session_state.query_state.update({
                'found_ids': f_ids, 'visited': visited, 'time': q_time,
                'last_geometry': coords, 'has_run': True,
                'geo_type': 'poly' # Marcamos como poly genérico
            })
            st.rerun()

with col2:
    st.subheader("Métricas de Estructura")
    colA, colB = st.columns(2)
    colA.metric("Construcción", f"{build_time:.2f} ms")
    colB.metric("Total Nodos", total_nodes)
    
    colC, colD = st.columns(2)
    colC.metric("Profundidad", max_depth)
    colD.metric("Ocupación", f"{avg_fill:.1f}%")
    
    st.progress(avg_fill / 100)
    if avg_fill < 40: st.caption("Estructura dispersa (mucha memoria vacía).")
    elif avg_fill > 80: st.caption("Estructura compacta.")

    st.markdown("---")
    st.subheader("Búsqueda")
    
    if st.session_state.query_state['has_run']:
        q_state = st.session_state.query_state
        st.metric("Tiempo", f"{q_state['time']:.4f} ms")
        st.metric("Puntos", len(q_state['found_ids']))
        
        visited = q_state['visited']
        efficiency = 100 - (visited / total_nodes * 100) if total_nodes > 0 else 0
        
        st.write(f"**Nodos Visitados:** {visited} / {total_nodes}")
        st.progress(visited / total_nodes if total_nodes > 0 else 0)
        st.caption(f"Ahorro: {efficiency:.1f}%")
        
        if st.button("Limpiar"):
            clear_search()
            st.rerun()
    else:
        st.info("Dibuja un Polígono o Rectángulo.")