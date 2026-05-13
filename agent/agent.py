from fastapi import FastAPI, HTTPException
from kubernetes import client, config
import os
import random
import string

app = FastAPI()

# Muestra el listado de pods en el namespace default, mostrando su IP, namespace y nombre.
@app.get("/pod/list")
async def get_all_pods():
    try:
        # Cargar la configuración dentro del clúster (para cuando se ejecuta dentro de un pod)
        config.load_incluster_config()
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error loading in-cluster config: {str(e)}")

    v1 = client.CoreV1Api()
    print("Listing pods in the 'default' namespace with their IPs:")
    ret = v1.list_namespaced_pod(namespace="default", watch=False)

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

# Crea un pod con la imagen de nginx:latest, con un puerto expuesto en el 80 y un nombre aleatorio. 
# El pod se crea en el namespace default
@app.post("/pod/nginx")
async def create_nginx_pod():
    try:
        config.load_incluster_config()
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error loading in-cluster config: {str(e)}")

    v1 = client.CoreV1Api()

    # Generar un nombre aleatorio para el pod
    pod_name = "nginx-" + \
        ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))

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
        raise HTTPException(
            status_code=500, detail=f"Error creating pod: {str(e)}")

    return {"message": f"Pod {pod_name} created successfully"}

# Crea una imagen con un job de Kubernetes usando Kaniko y la sube a un registro de contenedores
# a continuación, crea un deployment con la imagen creada, un service y un ingress para acceder al pod
@app.post("/image/nginx")
async def create_nginx_image():
    try:
        config.load_incluster_config()
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error loading in-cluster config: {str(e)}")

    batch_v1 = client.BatchV1Api()

    # Generar un nombre aleatorio para el job de kaniko
    job_name = "kaniko-" + \
        ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))

    # Definir la especificación del job de kaniko
    job = client.V1Job(
        metadata=client.V1ObjectMeta(name=job_name),
        spec=client.V1JobSpec(
            template=client.V1PodTemplateSpec(
                spec=client.V1PodSpec(
                    containers=[
                        client.V1Container(
                            name="kaniko",
                            image="gcr.io/kaniko-project/executor:debug",
                            args=[
                                "--context=git://github.com/juan-velasco/poc_kaniko.git",
                                f"--destination=jvelascoiti/poc_kaniko_images:latest"
                            ],
                            volume_mounts=[client.V1VolumeMount(
                                mount_path="/kaniko/.docker", name="kaniko-secret")],
                        )
                    ],
                    volumes=[client.V1Volume(name="kaniko-secret", secret=client.V1SecretVolumeSource(
                        secret_name="dockerhub-credentials", items=[client.V1KeyToPath(key="config.json", path="config.json")]))],
                    restart_policy="Never"
                )
            ),
            ttl_seconds_after_finished=300  # Eliminar el job después de 5 minutos
        )
    )

    # Crear el job de kaniko en el namespace 'default'
    try:
        batch_v1.create_namespaced_job(namespace="default", body=job)
    except client.exceptions.ApiException as e:
        raise HTTPException(
            status_code=500, detail=f"Error creating kaniko job: {str(e)}")
    
    
    # Crear el deployment a partir de la imagen creada
    apps_v1 = client.AppsV1Api()

    # Generar un nombre aleatorio para el deployment
    deployment_name = "nginx-deployment-" + \
        ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))

    # Definir la especificación del deployment
    deployment = client.V1Deployment(
        metadata=client.V1ObjectMeta(name=deployment_name),
        spec=client.V1DeploymentSpec(
            replicas=1,
            selector=client.V1LabelSelector(
                match_labels={"app": "nginx"}
            ),
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels={"app": "nginx"}),
                spec=client.V1PodSpec(
                    image_pull_secrets=[client.V1LocalObjectReference(name="regcred")],
                    containers=[
                        client.V1Container(
                            name="nginx",
                            image="jvelascoiti/poc_kaniko_images:latest",
                            ports=[client.V1ContainerPort(container_port=80)]
                        )
                    ]
                )
            )
        )
    )

    # Crear el deployment en el namespace 'default'
    try:
        apps_v1.create_namespaced_deployment(namespace="default", body=deployment)
    except client.exceptions.ApiException as e:
        raise HTTPException(
            status_code=500, detail=f"Error creating deployment: {str(e)}")

    # Crear el service para acceder al deployment
    service = client.V1Service(
        metadata=client.V1ObjectMeta(name="nginx-service"),
        spec=client.V1ServiceSpec(
            selector={"app": "nginx"},
            ports=[client.V1ServicePort(port=80, target_port=80)]
        )
    )

    # Crear el service en el namespace 'default'
    try:
        v1 = client.CoreV1Api()
        v1.create_namespaced_service(namespace="default", body=service)
    except client.exceptions.ApiException as e:
        raise HTTPException(
            status_code=500, detail=f"Error creating service: {str(e)}")

    # Crear el ingress para acceder al service, con el path hello-world.example/ejemplo/imagen-nginx1
    ingress = client.V1Ingress(
        metadata=client.V1ObjectMeta(name="nginx-ingress1"),
        spec=client.V1IngressSpec(
            rules=[client.V1IngressRule(
                host="hello-world.example",
                http=client.V1HTTPIngressRuleValue(
                    paths=[client.V1HTTPIngressPath(
                        path="/ejemplo/imagen-nginx1",
                        path_type="Prefix",
                        backend=client.V1IngressBackend(
                            service=client.V1IngressServiceBackend(
                                name="nginx-service",
                                port=client.V1ServiceBackendPort(number=80)
                            )
                        )
                    )]
                )
            )]
        )
    )

    # Crear el ingress en el namespace 'default'
    try:
        networking_v1 = client.NetworkingV1Api()
        networking_v1.create_namespaced_ingress(namespace="default", body=ingress)
    except client.exceptions.ApiException as e:
        raise HTTPException(
            status_code=500, detail=f"Error creating ingress: {str(e)}")

    return {"message": f"Image, service and ingress {job_name} created successfully"}
