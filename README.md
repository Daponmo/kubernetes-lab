# Kubernetes Lab · API de tareas

¿Qué ocurre con una API cuando aumenta el tráfico o cuando hay que revertir una actualización? En este laboratorio desplegarás una pequeña API de Python en un clúster local de **Minikube** y observarás cómo responde Kubernetes en ambos casos.

El objetivo es aprender a **mantener un servicio disponible mientras cambia la carga o la configuración**. La API devuelve una lista fija de tareas y funciona sin base de datos. Así puedes repetir los ejercicios en tu equipo sin contratar servicios en la nube.

## Del código al clúster

1. **Construcción y pruebas.** Docker empaqueta la [API](app.py) en una imagen. GitHub Actions ejecuta [las comprobaciones](check.sh) en cada cambio para validar el chart de Helm y probar el contenedor.
2. **Despliegue local.** Cargas la imagen en Minikube e instalas el [chart de Helm](chart/). El Deployment gestiona las réplicas de la API. Cada réplica se ejecuta en un pod y recibe la versión desde un ConfigMap y el token de acceso desde un Secret.
3. **Operación.** Generas tráfico para observar cómo el autoescalador horizontal (HPA) ajusta el número de réplicas según el uso de CPU. Después cambias la versión que muestra la API y usas el historial de Helm para recuperar la configuración anterior.

## Cómo llega una petición a la API

El controlador de Ingress recibe las peticiones dirigidas a `tasks.test`. La regla de Ingress identifica el Service de la API, que agrupa los pods disponibles bajo una dirección estable aunque las réplicas cambien.

```mermaid
flowchart LR
  Cliente --> Ingress --> Service --> Pods
  ConfigMap --> Pods
  Secret --> Pods
  HPA --> Deployment --> Pods
```

| Petición | Qué puedes comprobar |
| --- | --- |
| `GET /` | Qué pod respondió y qué versión muestra. Repite la petición durante la actualización para observar la transición de `v1` a `v2`. |
| `GET /healthz` | Si la API responde. Kubernetes usa esta ruta para decidir cuándo enviar tráfico al pod y cuándo reiniciar el contenedor tras fallos repetidos. |
| `GET /tasks` | Si funciona el control de acceso. Con un token válido recibes la lista de tareas. Sin él, la API devuelve `401 Unauthorized`. |

## 1. Comprobar la aplicación

Necesitas Bash, Docker, Helm 3, OpenSSL y curl 7.71 o posterior. Ejecuta desde la raíz del proyecto.

```bash
./check.sh
```

GitHub Actions ejecuta el mismo script en cada push y pull request. Valida el chart, construye la imagen y prueba las rutas HTTP con y sin autorización.

## 2. Desplegar en Minikube

Instala también Minikube y kubectl. Usa un perfil nuevo dedicado a este ejercicio. Los comandos siguientes usan el contexto que activa Minikube. Comprueba que sea `tasks-lab` antes de continuar.

```bash
minikube start -p tasks-lab --driver=docker
kubectl config current-context
```

```bash
minikube -p tasks-lab addons enable metrics-server
minikube -p tasks-lab addons enable ingress
minikube -p tasks-lab image load tasks:1.0
kubectl create namespace lab
openssl rand -hex 32 | tr -d '\n' | kubectl -n lab create secret generic tasks-auth --from-file=token=/dev/stdin
helm upgrade --install tasks ./chart -n lab --wait --timeout 5m
kubectl -n lab get pods,svc,ingress,hpa
```

El Secret se crea una sola vez fuera de Helm. Si aparece `CreateContainerConfigError`, comprueba que exista `tasks-auth` en el namespace `lab`. Para `ImagePullBackOff`, revisa que hayas cargado la imagen en el perfil correcto.

## 3. Probar el Ingress

En una terminal deja abierto el túnel local al controlador.

```bash
kubectl -n ingress-nginx port-forward svc/ingress-nginx-controller 8081:80
```

En otra terminal ejecuta estas peticiones. Espera la versión v1, un 401 y, por último, la lista de tareas. Este ejemplo usa HTTP local. No expongas el servicio a Internet.

```bash
curl -H 'Host: tasks.test' http://127.0.0.1:8081/
curl -i -H 'Host: tasks.test' http://127.0.0.1:8081/tasks
TOKEN=$(kubectl -n lab get secret tasks-auth -o jsonpath='{.data.token}' | openssl base64 -d -A)
curl -H 'Host: tasks.test' -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8081/tasks
unset TOKEN
```

## 4. Observar el autoescalado

Abre `kubectl -n lab get hpa -w`. Cuando haya métricas, genera tráfico durante dos minutos desde otra terminal.

```bash
kubectl -n lab run load --image=busybox:1.36 --restart=Never --rm -i -- sh -c 'end=$(($(date +%s)+120)); while [ "$(date +%s)" -lt "$end" ]; do wget -qO /dev/null http://tasks/; done'
```

El HPA busca un consumo medio del 60 % de los 50 mCPU solicitados por pod y ajusta entre 2 y 5 réplicas. Si no escala, revisa `kubectl top pods -n lab` y `kubectl describe hpa tasks -n lab`. La reducción de réplicas puede tardar varios minutos.

## 5. Actualizar y volver atrás

Mantén `kubectl -n lab get pods -w` abierto. El cambio de versión actualiza el ConfigMap y una anotación de la plantilla del pod. Kubernetes arranca un pod adicional y espera a que pase la sonda de disponibilidad antes de retirar otro.

```bash
helm upgrade tasks ./chart -n lab --set versionLabel=v2 --wait
curl -H 'Host: tasks.test' http://127.0.0.1:8081/
helm history tasks -n lab
helm rollback tasks 0 -n lab --wait
curl -H 'Host: tasks.test' http://127.0.0.1:8081/
```

Comprueba que la versión pasa de v2 a v1. Para terminar, detén el túnel con Ctrl+C. Puedes conservar el clúster con `minikube stop -p tasks-lab` o eliminar el perfil completo con `minikube delete -p tasks-lab`.
