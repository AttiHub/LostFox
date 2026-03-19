FROM node:20-alpine

WORKDIR /opt/meridian/worker

COPY package*.json ./
RUN npm ci --production

COPY . .

RUN mkdir -p /opt/meridian/uploads/tmp /opt/meridian/uploads/processed

EXPOSE 3100

CMD ["node", "index.js"]
