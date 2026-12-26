"""Errors that the API turns into a JSON answer with a matching status code."""


class ServiceError(Exception):
    status_code = 400


class Unauthorized(ServiceError):
    status_code = 401


class NotFound(ServiceError):
    status_code = 404


class Conflict(ServiceError):
    status_code = 409
