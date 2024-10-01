from fastapi import FastAPI, HTTPException
from kubernetes import client, config
import os
import random
import string

app = FastAPI()

@app.get("/pod/list")
async def get_all_pods():
    try:
        # Cargar la configuración dentro del clúster (para cuando se ejecuta dentro de un pod)
        config.load_incluster_config()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading in-cluster config: {str(e)}")    

    v1 = client.CoreV1Api()
    print("Listing pods with their IPs:")
    ret = v1.list_pod_for_all_namespaces(watch=False)
    
    # Convertir los objetos de Kubernetes a diccionarios
    pods = []
    for i in ret.items:
        pod = {
            "pod_ip": i.status.pod_ip,
            "namespace": i.metadata.namespace,
            "name": i.metadata.name
        }
        pods.append(pod)
    
    return pods

@app.post("/pod/nginx")
async def create_nginx_pod():
    try:
        config.load_incluster_config()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading in-cluster config: {str(e)}")
    
    v1 = client.CoreV1Api()

    # Generar un nombre aleatorio para el pod
    pod_name = "nginx-" + ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))

    # Definir la especificación del pod
    pod = client.V1Pod(
        metadata=client.V1ObjectMeta(name=pod_name),
        spec=client.V1PodSpec(
            containers=[
                client.V1Container(
                    name="nginx",
                    image="nginx:latest",
                    ports=[client.V1ContainerPort(container_port=80)]
                )
            ]
        )
    )

    # Crear el pod en el namespace 'default'
    try:
        v1.create_namespaced_pod(namespace="default", body=pod)
    except client.exceptions.ApiException as e:
        raise HTTPException(status_code=500, detail=f"Error creating pod: {str(e)}")

    return {"message": f"Pod {pod_name} created successfully"}
    