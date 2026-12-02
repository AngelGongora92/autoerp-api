# Especificación de Contrato para AUT-253 (Verificación de APIs Existentes)

## `GET /orders/{order_id}`
Confirma que la respuesta contenga la siguiente estructura consumida por la nueva vista en el frontend:

```json
{
  "orderId": 101,
  "cOrderId": "ORD-00101",
  "appointmentId": 45,
  "admStatusId": 2,
  "status": {
    "statusId": 1,
    "name": "En Proceso",
    "progressPercentage": 65
  },
  "orderDate": "2023-10-25T09:00:00Z",
  "cMileage": 45200,
  "fuelLevel": "3/4",
  "serviceBay": "Bahía 2",
  "customer": {
    "customerId": 12,
    "isCompany": false,
    "fname": "Juan",
    "lname": "Pérez",
    "cname": null,
    "phone": "555-0192",
    "email": "juan.perez@example.com"
  },
  "vehicle": {
    "vehicleId": 8,
    "make": "Toyota",
    "model": "Corolla",
    "year": 2020,
    "licensePlate": "ABC-1234",
    "vin": "1NXBR3HE8LZ123456"
  },
  "assignedAdvisor": {
    "userId": 3,
    "fullName": "Carlos Asesor"
  },
  "assignedMechanic": {
    "userId": 7,
    "fullName": "Pedro Mecánico"
  },
  "items": [
    {
      "orderItemId": 501,
      "reasonId": 10,
      "reason": {
        "reasonId": 10,
        "reason": "Mantenimiento 10,000 km"
      },
      "notes": "Revisión de frenos y cambio de aceite",
      "status": "approved"
    }
  ],
  "extraItems": {}
}
```
